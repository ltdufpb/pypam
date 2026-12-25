/* Faster versions of the functions with which pygame and SDL 2 draw images with transparency.
 *
 * On computers, pygame draws several pixels at a time; in browsers its authors turned that off. These draw four,
 * with the SIMD instructions of WebAssembly, and give exactly the same colors. web/fast_blit.js connects them.
 * Anything not handled here goes to the original function.
 *
 * To compile: make native
 */
#include <stdint.h>
#include <stddef.h>
#include <wasm_simd128.h>

typedef struct {
    uint32_t format; void *palette;
    uint8_t bits, bytes, padding[2];
    uint32_t r_mask, g_mask, b_mask, a_mask;
    uint8_t r_loss, g_loss, b_loss, a_loss, r_shift, g_shift, b_shift, a_shift;
} Format;

typedef struct {
    uint8_t *src; int src_w, src_h, src_pitch, src_skip;
    uint8_t *dst; int dst_w, dst_h, dst_pitch, dst_skip;
    Format *src_format, *dst_format;
    uint8_t *table; int flags; uint32_t colorkey; uint8_t r, g, b, a;
} Blit;

/* The original function of each kind, in the same order as in web/fast_blit.js. It is kept there because this
 * module shares Python's memory and must not have variables of its own. */
enum { PIXEL, PIXEL_SAME, PIXEL_REVERSED, SURFACE, SURFACE_KEY, SURFACE_SAME };
__attribute__((import_module("env"), import_name("original"))) void run_original(int kind, Blit *info);

static int simple(const Format *f) {
    return f->bytes == 4 && !(f->r_loss | f->g_loss | f->b_loss) && !((f->r_shift | f->g_shift | f->b_shift) & 7)
        && (!f->a_mask || (!f->a_loss && !(f->a_shift & 7)));
}

/* Moves the colors of four pixels to the places where the destination keeps them. */
static v128_t order(const Format *from, const Format *to) {
    uint8_t places[16];
    int free_place = 6 - to->r_shift / 8 - to->g_shift / 8 - to->b_shift / 8;
    for (int i = 0; i < 4; i++) {
        places[4 * i + to->r_shift / 8] = 4 * i + from->r_shift / 8;
        places[4 * i + to->g_shift / 8] = 4 * i + from->g_shift / 8;
        places[4 * i + to->b_shift / 8] = 4 * i + from->b_shift / 8;
        places[4 * i + free_place] = 255;  /* Becomes zero. */
    }
    return wasm_v128_load(places);
}

/* x / 255, exact for every product of two bytes. */
static inline v128_t over_255(v128_t x) {
    return wasm_u16x8_shr(wasm_i16x8_add(wasm_i16x8_add(x, wasm_i16x8_splat(1)), wasm_u16x8_shr(x, 8)), 8);
}

/* d + (s - d) * a / 255 for each byte, rounding towards zero as C does. */
static inline v128_t mix(v128_t s, v128_t d, v128_t a) {
    v128_t distance = wasm_v128_or(wasm_u8x16_sub_sat(s, d), wasm_u8x16_sub_sat(d, s));
    v128_t low = over_255(wasm_u16x8_extmul_low_u8x16(distance, a)), high = over_255(wasm_u16x8_extmul_high_u8x16(distance, a));
    v128_t step = wasm_u8x16_narrow_i16x8(low, high);
    return wasm_v128_bitselect(wasm_i8x16_add(d, step), wasm_i8x16_sub(d, step), wasm_u8x16_ge(s, d));
}

static inline v128_t blend(v128_t s, v128_t d, v128_t a, v128_t colors, v128_t color_places, v128_t alpha_place) {
    v128_t mixed = wasm_v128_and(mix(wasm_i8x16_swizzle(s, colors), d, a), color_places);
    /* Transparency of the result: a + d - a * d / 255. */
    v128_t product = wasm_u8x16_narrow_i16x8(over_255(wasm_u16x8_extmul_low_u8x16(a, d)), over_255(wasm_u16x8_extmul_high_u8x16(a, d)));
    v128_t alpha = wasm_i8x16_sub(wasm_i8x16_add(a, d), product);
    return wasm_v128_or(wasm_v128_and(alpha, alpha_place), mixed);
}

static inline v128_t load_some(const uint8_t *from, int pixels) {
    if (pixels == 2) return wasm_v128_load64_zero(from);
    v128_t all = wasm_i32x4_splat(0);
    if (pixels > 2) all = wasm_v128_load32_lane(from + 8, all, 2);
    if (pixels > 1) all = wasm_v128_load32_lane(from + 4, all, 1);
    return wasm_v128_load32_lane(from, all, 0);
}
static inline void store_some(uint8_t *to, v128_t all, int pixels) {
    if (pixels == 2) { wasm_v128_store64_lane(to, all, 0); return; }
    wasm_v128_store32_lane(to, all, 0);
    if (pixels > 1) wasm_v128_store32_lane(to + 4, all, 1);
    if (pixels > 2) wasm_v128_store32_lane(to + 8, all, 2);
}

/* Walks over the pixels. BODY receives s and d (the pixels to draw), and gives d the result. `beyond` marks the
 * places without a pixel at the end of a row. Games such as those like DOOM draw images just 2 pixels wide. */
#define SDL_AREA const int width = info->dst_w, height = info->dst_h, src_skip = info->src_skip, dst_skip = info->dst_skip;
#define EACH_PIXEL(BODY) \
    const v128_t missing = wasm_i32x4_make(0, (width & 3) > 1 ? 0 : -1, (width & 3) > 2 ? 0 : -1, -1); \
    for (int y = height; y > 0; y--, src += src_skip, dst += dst_skip) { \
        int left = width; \
        for (; left >= 4; left -= 4, src += 16, dst += 16) { \
            const v128_t beyond = wasm_i32x4_splat(0); v128_t s = wasm_v128_load(src), d; (void)beyond; \
            { BODY(wasm_v128_load(dst), wasm_v128_store(dst, d)) } \
        } \
        if (left > 0) { \
            const v128_t beyond = missing; v128_t s = load_some(src, left), d; (void)beyond; \
            { BODY(load_some(dst, left), store_some(dst, d, left)) } \
            src += 4 * left; dst += 4 * left; \
        } \
    }

/* Images with transparency in each pixel, in any order of colors. */
__attribute__((export_name("pixel"))) void pixel(Blit *info) {
    const Format *from = info->src_format, *to = info->dst_format;
    if (!simple(from) || !simple(to) || !from->a_mask) { run_original(PIXEL, info); return; }
    const uint8_t *src = info->src; uint8_t *dst = info->dst; SDL_AREA
    const v128_t colors = order(from, to);
    const uint32_t a = from->a_shift / 8 * 0x01010101u;
    const v128_t spread = wasm_i32x4_make(a, a + 0x04040404u, a + 0x08080808u, a + 0x0c0c0c0cu);
    const v128_t alpha_place = wasm_i32x4_splat(to->a_mask), alpha_from = wasm_i32x4_splat(from->a_mask);
    const v128_t color_places = wasm_i32x4_splat(to->r_mask | to->g_mask | to->b_mask), zero = wasm_i32x4_splat(0);
#define PIXEL_BODY(LOAD, STORE) \
    v128_t only_alpha = wasm_v128_and(s, alpha_from); \
    if (wasm_v128_any_true(only_alpha)) { \
        if (wasm_i32x4_all_true(wasm_v128_or(wasm_i32x4_eq(only_alpha, alpha_from), beyond))) { \
            d = wasm_v128_or(wasm_i8x16_swizzle(s, colors), alpha_place); STORE; \
        } else { \
            v128_t before = LOAD; \
            v128_t mixed = blend(s, wasm_v128_and(before, wasm_v128_or(color_places, alpha_place)), wasm_i8x16_swizzle(s, spread), colors, color_places, alpha_place); \
            d = wasm_v128_bitselect(before, mixed, wasm_i32x4_eq(only_alpha, zero)); STORE; \
        } \
    }
    EACH_PIXEL(PIXEL_BODY)
}

/* The same transparency for the whole image; with `key`, pixels of one color are not drawn. */
static inline void surface(Blit *info, int key) {
    const Format *from = info->src_format, *to = info->dst_format;
    if (!info->a) return;
    const uint8_t *src = info->src; uint8_t *dst = info->dst; SDL_AREA
    const v128_t colors = order(from, to), a = wasm_i8x16_splat(info->a), alpha_place = wasm_i32x4_splat(to->a_mask);
    const v128_t color_places = wasm_i32x4_splat(to->r_mask | to->g_mask | to->b_mask), used = wasm_v128_or(color_places, alpha_place);
    const v128_t color = wasm_i32x4_splat(info->colorkey);
#define SURFACE_BODY(LOAD, STORE) \
    v128_t before = LOAD; \
    d = blend(s, wasm_v128_and(before, used), a, colors, color_places, alpha_place); \
    if (key) d = wasm_v128_bitselect(before, d, wasm_i32x4_eq(s, color)); \
    STORE;
    EACH_PIXEL(SURFACE_BODY)
}
__attribute__((export_name("surface"))) void surface_plain(Blit *info) {
    if (simple(info->src_format) && simple(info->dst_format)) surface(info, 0); else run_original(SURFACE, info);
}
__attribute__((export_name("surface_key"))) void surface_key(Blit *info) {
    if (simple(info->src_format) && simple(info->dst_format)) surface(info, 1); else run_original(SURFACE_KEY, info);
}

/* SDL uses other, less exact arithmetic when the colors are in the common orders. The same is done here. */
static inline v128_t rough(v128_t s, v128_t d, v128_t a) {
    const v128_t outer = wasm_i32x4_splat(0xff00ff), middle = wasm_i32x4_splat(0xff00);
    v128_t s1 = wasm_v128_and(s, outer), d1 = wasm_v128_and(d, outer), s2 = wasm_v128_and(s, middle), d2 = wasm_v128_and(d, middle);
    d1 = wasm_v128_and(wasm_i32x4_add(d1, wasm_u32x4_shr(wasm_i32x4_mul(wasm_i32x4_sub(s1, d1), a), 8)), outer);
    d2 = wasm_v128_and(wasm_i32x4_add(d2, wasm_u32x4_shr(wasm_i32x4_mul(wasm_i32x4_sub(s2, d2), a), 8)), middle);
    return wasm_v128_or(d1, d2);
}
static inline void pixel_common(Blit *info, int reversed) {
    const uint8_t *src = info->src; uint8_t *dst = info->dst; SDL_AREA
    const v128_t alpha_mask = wasm_i32x4_splat(0xff000000), zero = wasm_i32x4_splat(0), full = wasm_i32x4_splat(255);
#define COMMON_BODY(LOAD, STORE) \
    v128_t only_alpha = wasm_v128_and(s, alpha_mask); \
    if (wasm_v128_any_true(only_alpha)) { \
        if (reversed) s = wasm_i8x16_shuffle(s, s, 2, 1, 0, 3, 6, 5, 4, 7, 10, 9, 8, 11, 14, 13, 12, 15); \
        v128_t opaque = wasm_i32x4_eq(only_alpha, alpha_mask); \
        if (wasm_i32x4_all_true(wasm_v128_or(opaque, beyond))) { d = s; STORE; } \
        else { \
            v128_t before = LOAD, a = wasm_u32x4_shr(only_alpha, 24); \
            v128_t alpha = wasm_i32x4_add(a, wasm_u32x4_shr(wasm_i32x4_mul(wasm_u32x4_shr(before, 24), wasm_v128_xor(a, full)), 8)); \
            d = wasm_v128_or(rough(s, before, a), wasm_i32x4_shl(alpha, 24)); \
            d = wasm_v128_bitselect(s, d, opaque); \
            d = wasm_v128_bitselect(before, d, wasm_i32x4_eq(only_alpha, zero)); STORE; \
        } \
    }
    EACH_PIXEL(COMMON_BODY)
}
__attribute__((export_name("pixel_same"))) void pixel_same(Blit *info) { pixel_common(info, 0); }
__attribute__((export_name("pixel_reversed"))) void pixel_reversed(Blit *info) { pixel_common(info, 1); }

__attribute__((export_name("surface_same"))) void surface_same(Blit *info) {
    if (info->a == 128) { run_original(SURFACE_SAME, info); return; }
    const uint8_t *src = info->src; uint8_t *dst = info->dst; SDL_AREA
    const v128_t a = wasm_i32x4_splat(info->a), opaque = wasm_i32x4_splat(0xff000000);
#define SAME_BODY(LOAD, STORE) d = wasm_v128_or(rough(s, LOAD, a), opaque); STORE;
    EACH_PIXEL(SAME_BODY)
}

/* ------------------------------------------------------------------ pygame's own blit */

typedef struct { int x, y, w, h; } Rect;
typedef struct { void *dst; int identity; void *blit, *data; Blit info; } Map;
_Static_assert(offsetof(Map, info.a) == 79, "not the layout of SDL 2");
typedef struct {
    uint32_t flags; Format *format; int w, h, pitch; uint8_t *pixels; void *userdata; int locked; void *list; Rect clip; Map *map;
} Surface;
enum { ADD = 1, SUB, MULT, MIN, MAX, RGBA_ADD, RGBA_SUB, RGBA_MULT, RGBA_MIN, RGBA_MAX = 16, PREMULTIPLIED };
#define RLE 2           /* In Surface.flags */
#define ANY_BLEND 0xf0  /* In Map.info.flags */
#define BLEND 0x10

/* ((s - d) * a + s) / 256 + d for each byte, which is how pygame mixes. */
static inline v128_t pygame_mix(v128_t s, v128_t d, v128_t a) {
#define HALF(PART) wasm_u16x8_shr(wasm_i16x8_sub(wasm_i16x8_add(wasm_i16x8_add(wasm_i16x8_shl(wasm_u16x8_extend_##PART##_u8x16(d), 8), \
        wasm_u16x8_extend_##PART##_u8x16(s)), wasm_u16x8_extmul_##PART##_u8x16(s, a)), wasm_u16x8_extmul_##PART##_u8x16(d, a)), 8)
    return wasm_u8x16_narrow_i16x8(HALF(low), HALF(high));
#undef HALF
}
static inline v128_t times_255(v128_t a, v128_t b) {  /* a * b / 255 */
    return wasm_u8x16_narrow_i16x8(over_255(wasm_u16x8_extmul_low_u8x16(a, b)), over_255(wasm_u16x8_extmul_high_u8x16(a, b)));
}
static inline v128_t times_256(v128_t a, v128_t b, int extra) {  /* (a * b + extra) / 256 */
    v128_t more = wasm_i16x8_splat(extra);
    return wasm_u8x16_narrow_i16x8(wasm_u16x8_shr(wasm_i16x8_add(wasm_u16x8_extmul_low_u8x16(a, b), more), 8),
                                   wasm_u16x8_shr(wasm_i16x8_add(wasm_u16x8_extmul_high_u8x16(a, b), more), 8));
}

/* Does what pygame_Blit does and returns 1, or changes nothing and returns 0. */
__attribute__((export_name("pygame_blit"))) int pygame_blit(Surface *from, Rect *area, Surface *to, Rect *place, int flags) {
    if (!from || !to || !place || from->locked || to->locked || ((from->flags | to->flags) & RLE)) return 0;
    const Format *f = from->format, *t = to->format;
    if (!simple(f) || !simple(t)) return 0;
    if (from->pixels < to->pixels + to->pitch * to->h && to->pixels < from->pixels + from->pitch * from->h) return 0;

    const int from_blends = from->map->info.flags & ANY_BLEND, to_blends = to->map->info.flags & ANY_BLEND;
    const int from_alpha = from_blends && f->a_mask, to_alpha = to_blends && t->a_mask;
    if (flags == 0) {
        if (!from_alpha) return 0;
    } else if (flags == PREMULTIPLIED) {
        if (!from_alpha || (t->a_mask && !to_alpha)) return 0;
    } else if ((flags >= RGBA_ADD && flags <= RGBA_MIN) || flags == RGBA_MAX) {
        if (!to_alpha) flags = flags == RGBA_MAX ? MAX : flags - 5;
        else if (!from_alpha) return 0;
    } else if (flags < ADD || flags > MAX) return 0;
    if (flags >= ADD && flags <= MAX && from_blends && t->a_mask && !to_alpha) return 0;

    /* The part of the image that is inside both surfaces. */
    int x = area ? area->x : 0, y = area ? area->y : 0, width = area ? area->w : from->w, height = area ? area->h : from->h, d;
    int left_edge = place->x, top_edge = place->y;
    if (x < 0) { width += x; left_edge -= x; x = 0; }
    if (from->w - x < width) width = from->w - x;
    if (y < 0) { height += y; top_edge -= y; y = 0; }
    if (from->h - y < height) height = from->h - y;
    if ((d = to->clip.x - left_edge) > 0) { width -= d; left_edge += d; x += d; }
    if ((d = left_edge + width - to->clip.x - to->clip.w) > 0) width -= d;
    if ((d = to->clip.y - top_edge) > 0) { height -= d; top_edge += d; y += d; }
    if ((d = top_edge + height - to->clip.y - to->clip.h) > 0) height -= d;
    if (width > 0 && height > 0) *place = (Rect){left_edge, top_edge, width, height};
    else { *place = (Rect){left_edge, top_edge, 0, 0}; return 1; }

    const uint8_t *src = from->pixels + y * from->pitch + x * 4;
    uint8_t *dst = to->pixels + top_edge * to->pitch + left_edge * 4;
    const int src_skip = from->pitch - width * 4, dst_skip = to->pitch - width * 4;
    const v128_t colors = order(f, t), alpha_place = wasm_i32x4_splat(t->a_mask), zero = wasm_i32x4_splat(0);
    const v128_t color_places = wasm_i32x4_splat(t->r_mask | t->g_mask | t->b_mask);
    const uint32_t a = f->a_shift / 8 * 0x01010101u;
    const v128_t spread = wasm_i32x4_make(a, a + 0x04040404u, a + 0x08080808u, a + 0x0c0c0c0cu), full = wasm_i32x4_splat(-1);

    if (flags == 0) {
        const int whole = from->map->info.a;
        const v128_t alpha_of_all = wasm_i8x16_splat(whole);
#define ALPHA_BODY(LOAD, STORE) \
        v128_t alpha = wasm_i8x16_swizzle(s, spread); \
        if (whole != 255) alpha = times_255(alpha, alpha_of_all); \
        s = wasm_i8x16_swizzle(s, colors); \
        if (wasm_i8x16_all_true(wasm_v128_or(wasm_i8x16_eq(alpha, full), beyond))) { d = wasm_v128_or(s, alpha_place); STORE; } \
        else { \
            v128_t before = LOAD; \
            v128_t mixed = wasm_v128_and(pygame_mix(s, before, alpha), color_places); \
            if (t->a_mask) { \
                v128_t sum = wasm_i8x16_sub(wasm_i8x16_add(alpha, before), times_255(alpha, before)); \
                mixed = wasm_v128_or(mixed, wasm_v128_and(sum, alpha_place)); \
                v128_t alone = wasm_v128_or(s, wasm_v128_and(alpha, alpha_place)); \
                mixed = wasm_v128_bitselect(alone, mixed, wasm_i32x4_eq(wasm_v128_and(before, alpha_place), zero)); \
            } \
            d = mixed; STORE; \
        }
        EACH_PIXEL(ALPHA_BODY)
        return 1;
    }

    /* The alpha of the image goes with its colors in the modes that also mix it. */
    const int with_alpha = flags > MAX;
    const v128_t kept = from_blends ? alpha_place : wasm_v128_not(color_places);
#define MODE(OPERATION) { \
        EACH_PIXEL(OPERATION) \
        return 1; \
    }
#define PREPARE(LOAD) \
        v128_t before = LOAD; \
        v128_t moved = wasm_i8x16_swizzle(s, colors); \
        if (with_alpha) moved = wasm_v128_or(moved, wasm_v128_and(wasm_i8x16_swizzle(s, spread), alpha_place));
#define FINISH(RESULT, STORE) \
        v128_t result = RESULT; \
        d = with_alpha ? wasm_v128_and(result, wasm_v128_or(color_places, alpha_place)) \
                       : wasm_v128_or(wasm_v128_and(result, color_places), wasm_v128_and(before, kept)); \
        STORE;
#define ADD_BODY(LOAD, STORE) PREPARE(LOAD) FINISH(wasm_u8x16_add_sat(before, moved), STORE)
#define SUB_BODY(LOAD, STORE) PREPARE(LOAD) FINISH(wasm_u8x16_sub_sat(before, moved), STORE)
#define MULT_BODY(LOAD, STORE) PREPARE(LOAD) FINISH(times_256(before, moved, 255), STORE)
#define MIN_BODY(LOAD, STORE) PREPARE(LOAD) FINISH(wasm_u8x16_min(before, moved), STORE)
#define MAX_BODY(LOAD, STORE) PREPARE(LOAD) FINISH(wasm_u8x16_max(before, moved), STORE)
/* s + d - (d + 1) * a / 256, except where the image is fully opaque or transparent. */
#define PREMULTIPLIED_BODY(LOAD, STORE) PREPARE(LOAD) \
        v128_t alpha = wasm_i8x16_swizzle(s, spread); \
        v128_t low = wasm_u16x8_shr(wasm_i16x8_add(wasm_u16x8_extmul_low_u8x16(before, alpha), wasm_u16x8_extend_low_u8x16(alpha)), 8); \
        v128_t high = wasm_u16x8_shr(wasm_i16x8_add(wasm_u16x8_extmul_high_u8x16(before, alpha), wasm_u16x8_extend_high_u8x16(alpha)), 8); \
        v128_t sum = wasm_i8x16_sub(wasm_i8x16_add(moved, before), wasm_u8x16_narrow_i16x8(low, high)); \
        sum = wasm_v128_bitselect(moved, sum, wasm_i8x16_eq(alpha, full)); \
        sum = wasm_v128_bitselect(before, sum, wasm_i8x16_eq(alpha, zero)); \
        FINISH(sum, STORE)
    switch (flags) {
        case ADD: case RGBA_ADD: MODE(ADD_BODY)
        case SUB: case RGBA_SUB: MODE(SUB_BODY)
        case MULT: case RGBA_MULT: MODE(MULT_BODY)
        case MIN: case RGBA_MIN: MODE(MIN_BODY)
        case MAX: case RGBA_MAX: MODE(MAX_BODY)
        default: MODE(PREMULTIPLIED_BODY)
    }
}

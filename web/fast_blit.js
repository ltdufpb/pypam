// Connects the drawing functions of native/blit.c to pygame and SDL, about 30 times faster for transparent images.
//
// 1. pygame_Blit, pygame's own function, receives a few extra instructions at its start while the browser loads
//    pygame: they call the fast version, and the original code only runs if that one did not handle the image.
// 2. SDL keeps in each image the address of the function that draws it, and calls it through WebAssembly's
//    table. So it is enough to draw a small image of each kind, see which function SDL chose, and replace it.
//
// With another version of pygame, or a browser without SIMD, nothing changes and pygame works at its own speed.

const KINDS = ["pixel", "pixel_same", "pixel_reversed", "surface", "surface_key", "surface_same"];
const STACK = 65536;
// pygame_Blit in pygame-ce 2.5.7 for Pyodide 314: number and size, found with a profile. tests/test_pygame.py checks it.
const PYGAME_BLIT = { number: 1655, bytes: 68599, parameters: 5 };

// Inserts at the start of a function: if (table[slot](the same parameters)) return 0;
// Returns the new file, or null if it is not the expected one.
export function insertCall(file, slot, { number, bytes, parameters } = PYGAME_BLIT) {
  let at = 8, imports = 0, types = [], code = null;
  const read = () => {
    let value = 0, shift = 0, byte;
    do { byte = file[at++]; value |= (byte & 127) << shift; shift += 7; } while (byte & 128);
    return value >>> 0;
  };
  const skip = () => { const length = read(); at += length; };
  const write = (value) => {
    const out = [];
    do { out.push((value & 127) | (value > 127 ? 128 : 0)); value >>>= 7; } while (value);
    return out;
  };
  const writeSigned = (value) => {
    const out = [];
    for (;;) {
      const byte = value & 127;
      value >>= 7;
      if ((value === 0 && !(byte & 64)) || (value === -1 && byte & 64)) return [...out, byte];
      out.push(byte | 128);
    }
  };
  const skipLimits = () => { const flags = read(); read(); if (flags & 1) read(); };
  while (at < file.length) {
    const start = at, section = file[at++], size = read(), content = at;
    if (section === 2) {
      for (let left = read(); left > 0; left--) {
        for (let i = 0; i < 2; i++) skip();
        const kind = file[at++];
        if (kind === 0) { read(); imports++; }
        else if (kind === 1) { at++; skipLimits(); }
        else if (kind === 2) skipLimits();
        else if (kind === 3) at += 2;
        else { at++; read(); }
      }
    } else if (section === 3) {
      for (let left = read(); left > 0; left--) types.push(read());
    } else if (section === 10) {
      code = { start, content, end: content + size };
      break;
    }
    at = content + size;
  }
  if (!code || number < imports) return null;
  at = code.content; read();
  for (let i = imports; i < number; i++) skip();
  const bodyStart = at, bodySize = read(), localsStart = at;
  if (bodySize !== bytes) return null;
  for (let groups = read(); groups > 0; groups--) { read(); at++; }
  const added = [];
  for (let i = 0; i < parameters; i++) added.push(0x20, i);                     // local.get i
  added.push(0x41, ...writeSigned(slot));                                        // i32.const slot
  added.push(0x11, ...write(types[number - imports]), 0);                        // call_indirect
  added.push(0x04, 0x40, 0x41, 0, 0x0f, 0x0b);                                   // if: i32.const 0, return, end
  const newSize = write(bodySize + added.length), grew = added.length + newSize.length - (localsStart - bodyStart);
  const sectionSize = write(code.end - code.content + grew);
  const parts = [file.subarray(0, code.start + 1), sectionSize, file.subarray(code.content, bodyStart), newSize,
                 file.subarray(localsStart, at), added, file.subarray(at)];
  const result = new Uint8Array(parts.reduce((sum, part) => sum + part.length, 0));
  let position = 0;
  for (const part of parts) { result.set(part, position); position += part.length; }
  return result;
}

// Loads the fast functions. `memory` and `table` are Python's.
export function startFastBlit(module, { memory, table }) {
  const originals = {};
  const { exports } = new WebAssembly.Instance(module, { env: { memory, original: (kind, info) => originals[KINDS[kind]](info) } });
  return {
    exports,
    // They share Python's memory, so their stack must be a piece that Python knows to be in use.
    setStack(address) { exports.__stack_pointer.value = address + STACK; },
    stackSize: STACK,
    // Receives the address of a Python Surface that was already drawn, and its kind.
    replace(surface, kind) {
      const words = new Uint32Array(memory.buffer);
      const sdlSurface = words[(surface >> 2) + 2], map = words[(sdlSurface + 52) >> 2], index = words[(map + 12) >> 2];
      if (!index || originals[kind]) return false;
      originals[kind] = table.get(index);
      table.set(index, exports[kind]);
      return true;
    },
  };
}

"""The windows as an SVG picture, from the same items that the page draws."""

import math
from html import escape

from . import _base


def picture():
    app = _base.app
    shown = [window for window in app.windows if window._shown]
    if not shown:
        return None
    width = max(window._x + window._width if window._floating else window._width for window in shown)
    height = max(window._y + window._height if window._floating else window._height for window in shown)
    parts, clips = [], {}
    for _, (kind, clip, *values) in app.items():
        drawn = DRAW[kind](*values)
        name = clips.setdefault(tuple(clip), f"c{len(clips)}")
        parts.append(f'<g clip-path="url(#{name})">{drawn}</g>' if tuple(clip) != (0, 0, width, height) else drawn)
    edges = "".join(f'<clipPath id="{name}"><rect x="{x}" y="{y}" width="{w}" height="{h}"/></clipPath>' for (x, y, w, h), name in clips.items())
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{width}" height="{height}" viewBox="0 0 {width} {height}">'
            f'<defs>{edges}</defs><rect width="100%" height="100%" fill="{_base.BACKGROUND}"/>{"".join(parts)}</svg>').encode()


def paint(fill, stroke, width, dash=None):
    text = f' fill="{fill or "none"}"'
    if stroke and width:
        text += f' stroke="{stroke}" stroke-width="{width:g}"' + (f' stroke-dasharray="{",".join(map(str, dash))}"' if dash else "")
    return text


def path(points, closed, smooth, fill, stroke, width, cap="butt", join="round", dash=None):
    pairs = [f"{x:g} {y:g}" for x, y in zip(points[::2], points[1::2])]
    count = len(pairs)
    if smooth and count > 2:
        at = lambda i: (points[2 * (i % count)], points[2 * (i % count) + 1])
        middle = lambda i: "{:g} {:g}".format((at(i)[0] + at(i + 1)[0]) / 2, (at(i)[1] + at(i + 1)[1]) / 2)
        if closed:
            data = f"M{middle(0)}" + "".join(f"Q{pairs[i % count]} {middle(i)}" for i in range(1, count + 1))
        else:
            data = f"M{pairs[0]}" + "".join(f"Q{pairs[i]} {pairs[-1] if i == count - 2 else middle(i)}" for i in range(1, count - 1))
    else:
        data = "M" + "L".join(pairs)
    return f'<path d="{data}{"Z" if closed else ""}" fill-rule="evenodd" stroke-linecap="{cap}" stroke-linejoin="{join}"{paint(fill, stroke, width, dash)}/>'


def oval(x, y, width, height, fill, stroke, line, dash=None):
    return f'<ellipse cx="{x + width / 2:g}" cy="{y + height / 2:g}" rx="{abs(width / 2):g}" ry="{abs(height / 2):g}"{paint(fill, stroke, line, dash)}/>'


def arc(x, y, width, height, start, extent, style, fill, stroke, line, dash=None):
    cx, cy, rx, ry = x + width / 2, y + height / 2, width / 2, height / 2
    at = lambda angle: f"{cx + rx * math.cos(math.radians(angle)):g} {cy - ry * math.sin(math.radians(angle)):g}"
    curve = f"A{rx:g} {ry:g} 0 {int(abs(extent) > 180)} {int(extent < 0)} {at(start + extent)}"
    data = f"M{cx:g} {cy:g}L{at(start)}{curve}Z" if style == "pieslice" else f"M{at(start)}{curve}" + ("Z" if style == "chord" else "")
    return f'<path d="{data}"{paint(None if style == "arc" else fill, stroke, line, dash)}/>'


def rectangle(x, y, width, height, fill, stroke, line, radius, dash=None):
    return f'<rect x="{x:g}" y="{y:g}" width="{max(0, width):g}" height="{max(0, height):g}" rx="{radius}"{paint(fill, stroke, line, dash)}/>'


def text(x, y, value, font, ink, angle, underline):
    turn = f' transform="rotate({-angle:g} {x:g} {y:g})"' if angle else ""
    return f'<text x="{x:g}" y="{y:g}" style="font:{escape(font)};white-space:pre" fill="{ink}"{turn}{" text-decoration=" + chr(34) + "underline" + chr(34) if underline else ""}>{escape(value)}</text>'


def image(x, y, width, height, address):
    return f'<image x="{x:g}" y="{y:g}" width="{width}" height="{height}" href="{address}"/>'


DRAW = {"path": path, "oval": oval, "arc": arc, "rectangle": rectangle, "text": text, "image": image}

// Draws the windows of turtle and tkinter. Python sends only the items that changed.
export class Drawing {
  constructor() { this.items = new Map(); this.order = []; this.images = new Map(); this.changed = true; this.scale = 1; this.size = { width: 1, height: 1 }; }

  change({ items = {}, order, background }) {
    for (const [id, item] of Object.entries(items)) this.items.set(+id, item);
    if (order) {
      this.order = order;
      const kept = new Set(order);
      for (const id of this.items.keys()) if (!kept.has(id)) this.items.delete(id);
    }
    if (background) this.background = background;
    this.changed = true;
  }

  resize(canvas, size, scale) {
    this.size = size;
    this.scale = scale * (globalThis.devicePixelRatio || 1);
    canvas.width = Math.round(size.width * this.scale);
    canvas.height = Math.round(size.height * this.scale);
    this.changed = true;
    this.draw(canvas);
  }

  draw(canvas) {
    if (!this.changed) return;
    this.changed = false;
    const pen = canvas.getContext("2d");
    pen.setTransform(this.scale, 0, 0, this.scale, 0, 0);
    pen.fillStyle = this.background || "#ffffff";
    pen.fillRect(0, 0, this.size.width, this.size.height);
    for (const id of this.order) { const item = this.items.get(id); if (item) this.drawItem(pen, item); }
  }

  // Items are [kind, clip, ...values]. clip: [x, y, width, height] or null.
  drawItem(pen, [kind, clip, ...values]) {
    pen.save();
    if (clip) { pen.beginPath(); pen.rect(...clip); pen.clip(); }
    this[kind](pen, ...values);
    pen.restore();
  }

  finish(pen, fill, stroke, width, dash) {
    if (fill) { pen.fillStyle = fill; pen.fill("evenodd"); }
    if (stroke && width) { pen.strokeStyle = stroke; pen.lineWidth = width; if (dash) pen.setLineDash(dash); pen.stroke(); }
  }
  // points: [x, y, x, y...]
  path(pen, points, closed, smooth, fill, stroke, width, cap, join, dash) {
    pen.beginPath();
    pen.lineCap = cap || "butt"; pen.lineJoin = join || "round";
    const n = points.length / 2, at = (i) => [points[2 * (i % n)], points[2 * (i % n) + 1]];
    if (smooth && n > 2) {
      const middle = (i) => { const [a, b] = at(i), [c, d] = at(i + 1); return [(a + c) / 2, (b + d) / 2]; };
      if (closed) { pen.moveTo(...middle(0)); for (let i = 1; i <= n; i++) pen.quadraticCurveTo(...at(i), ...middle(i)); }
      else { pen.moveTo(...at(0)); for (let i = 1; i < n - 1; i++) pen.quadraticCurveTo(...at(i), ...(i === n - 2 ? at(n - 1) : middle(i))); }
    } else for (let i = 0; i < n; i++) i ? pen.lineTo(...at(i)) : pen.moveTo(...at(i));
    if (closed) pen.closePath();
    this.finish(pen, fill, stroke, width, dash);
  }
  oval(pen, x, y, width, height, fill, stroke, line, dash) {
    pen.beginPath();
    pen.ellipse(x + width / 2, y + height / 2, Math.abs(width / 2), Math.abs(height / 2), 0, 0, 2 * Math.PI);
    this.finish(pen, fill, stroke, line, dash);
  }
  // Angles in degrees, counterclockwise as in tkinter. style: pieslice, chord or arc.
  arc(pen, x, y, width, height, start, extent, style, fill, stroke, line, dash) {
    const turn = -Math.PI / 180;
    pen.beginPath();
    if (style === "pieslice") pen.moveTo(x + width / 2, y + height / 2);
    pen.ellipse(x + width / 2, y + height / 2, Math.abs(width / 2), Math.abs(height / 2), 0, start * turn, (start + extent) * turn, extent > 0);
    if (style !== "arc") pen.closePath();
    this.finish(pen, style === "arc" ? null : fill, stroke, line, dash);
  }
  rectangle(pen, x, y, width, height, fill, stroke, line, radius, dash) {
    pen.beginPath();
    if (radius && pen.roundRect) pen.roundRect(x, y, width, height, radius); else pen.rect(x, y, width, height);
    this.finish(pen, fill, stroke, line, dash);
  }
  // Each line of a text is an item: x is where it starts and y its baseline.
  text(pen, x, y, text, font, color, angle, underline) {
    pen.translate(x, y);
    if (angle) pen.rotate(-angle * Math.PI / 180);
    pen.font = font; pen.fillStyle = color; pen.textBaseline = "alphabetic";
    pen.fillText(text, 0, 0);
    if (underline) pen.fillRect(0, 2, pen.measureText(text).width, 1);
  }
  image(pen, x, y, width, height, address) {
    let image = this.images.get(address);
    if (!image) {
      image = new Image();
      image.onload = () => { this.changed = true; };
      image.src = address;
      this.images.set(address, image);
      if (this.images.size > 300) this.images.delete(this.images.keys().next().value);
    }
    if (image.complete && image.naturalWidth) pen.drawImage(image, x, y, width, height);
  }
}

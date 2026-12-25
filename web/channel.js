// The channel between the page and Python, which runs in a worker and never stops to receive messages.
// All of it is shared memory. The page writes events; Python writes text, frames and sound.

const CONTROL = 16, EVENTS_BYTES = 2 ** 20, SOUND_SAMPLES = 2 ** 15, OUTPUT_BYTES = 2 ** 18;
// Positions in the control array.
export const WRITTEN = 0, READ = 1, SOUND_WRITTEN = 2, SOUND_READ = 3, SOUND_RATE = 4, INTERRUPT = 5, MIDDLE = 6, OUTPUT_WRITTEN = 7, OUTPUT_READ = 8;
const FRESH = 4;  // Marks a frame that the page has not drawn yet.

export function createChannel(sampleRate = 44100) {
  const channel = openChannel({
    control: new SharedArrayBuffer(CONTROL * 4),
    events: new SharedArrayBuffer(EVENTS_BYTES),
    sound: new SharedArrayBuffer(SOUND_SAMPLES * 2 * 4),
    output: new SharedArrayBuffer(OUTPUT_BYTES),
  });
  channel.control[SOUND_RATE] = sampleRate;
  return channel;
}

export function openChannel(buffers) {
  return {
    buffers,
    control: new Int32Array(buffers.control),
    events: new Uint8Array(buffers.events),
    sound: new Float32Array(buffers.sound),
    output: new Uint8Array(buffers.output),
  };
}

const encoder = new TextEncoder(), decoder = new TextDecoder();

// Returns false if there is no room: the program is not reading its events.
export function sendEvent(channel, event) {
  const { control, events } = channel;
  const data = encoder.encode(JSON.stringify(event));
  const written = Atomics.load(control, WRITTEN), used = (written - Atomics.load(control, READ)) | 0;
  if (used + data.length + 4 > events.length) return false;
  const put = (position, byte) => { events[(position >>> 0) % events.length] = byte; };
  for (let i = 0; i < 4; i++) put(written + i, data.length >>> (8 * i));
  data.forEach((byte, i) => put(written + 4 + i, byte));
  Atomics.store(control, WRITTEN, (written + 4 + data.length) | 0);
  Atomics.notify(control, WRITTEN);
  return true;
}

export function receiveEvents(channel) {
  const { control, events } = channel, received = [];
  let read = Atomics.load(control, READ);
  const written = Atomics.load(control, WRITTEN);
  const get = (position) => events[(position >>> 0) % events.length];
  while (read !== written) {
    let length = 0;
    for (let i = 0; i < 4; i++) length |= get(read + i) << (8 * i);
    const data = new Uint8Array(length);
    for (let i = 0; i < length; i++) data[i] = get(read + 4 + i);
    received.push(JSON.parse(decoder.decode(data)));
    read = (read + 4 + length) | 0;
  }
  Atomics.store(control, READ, read);
  return received;
}

// Text for the terminal. If the page does not keep up, Python waits: an endless print does not fill the memory.
export function writeOutput({ control, output }, bytes) {
  for (let start = 0; start < bytes.length;) {
    const written = Atomics.load(control, OUTPUT_WRITTEN), read = Atomics.load(control, OUTPUT_READ);
    const room = output.length - ((written - read) | 0);
    if (!room) {
      if (Atomics.load(control, INTERRUPT)) return;
      Atomics.wait(control, OUTPUT_READ, read, 100);
      continue;
    }
    const position = (written >>> 0) % output.length, size = Math.min(room, output.length - position, bytes.length - start);
    output.set(bytes.subarray(start, start + size), position);
    Atomics.store(control, OUTPUT_WRITTEN, (written + size) | 0);
    start += size;
  }
}

export function readOutput({ control, output }) {
  const written = Atomics.load(control, OUTPUT_WRITTEN);
  let read = Atomics.load(control, OUTPUT_READ);
  const bytes = new Uint8Array((written - read) | 0);
  for (let i = 0; i < bytes.length; i++, read = (read + 1) | 0) bytes[i] = output[(read >>> 0) % output.length];
  Atomics.store(control, OUTPUT_READ, read);
  if (bytes.length) Atomics.notify(control, OUTPUT_READ);
  return bytes;
}

// Frames: Python draws in one buffer, the page shows another, and the third passes between them.
// Neither waits for the other, and the page always gets the newest complete frame.
export class FrameWriter {
  constructor(channel, width, height) {
    this.control = channel.control;
    this.buffers = [0, 1, 2].map(() => new SharedArrayBuffer(width * height * 4));
    this.views = this.buffers.map((buffer) => new Uint8ClampedArray(buffer));
    this.back = 0;
    Atomics.store(this.control, MIDDLE, 1);
  }
  get data() { return this.views[this.back]; }
  // Returns whether the page had already taken the previous frame.
  publish() {
    const previous = Atomics.exchange(this.control, MIDDLE, this.back | FRESH);
    this.back = previous & 3;
    return !(previous & FRESH);
  }
}

export class FrameReader {
  constructor(channel, buffers, width, height) {
    Object.assign(this, { control: channel.control, width, height, front: 2 });
    this.views = buffers.map((buffer) => new Uint8ClampedArray(buffer));
    this.image = new ImageData(width, height);  // A canvas does not accept shared memory.
  }
  // Returns the newest frame, or null when nothing changed.
  take() {
    if (!(Atomics.load(this.control, MIDDLE) & FRESH)) return null;
    this.front = Atomics.exchange(this.control, MIDDLE, this.front) & 3;
    this.image.data.set(this.views[this.front]);
    return this.image;
  }
}

// Sound: a circle of stereo samples, which the audio thread of the page plays.
export function soundQueued({ control, sound }) {
  return ((Atomics.load(control, SOUND_WRITTEN) - Atomics.load(control, SOUND_READ)) | 0) / 2;
}

export function writeSound({ control, sound }, left, right) {
  let position = Atomics.load(control, SOUND_WRITTEN);
  for (let i = 0; i < left.length; i++) {
    sound[(position >>> 0) % sound.length] = left[i];
    sound[((position + 1) >>> 0) % sound.length] = right[i];
    position = (position + 2) | 0;
  }
  Atomics.store(control, SOUND_WRITTEN, position);
}

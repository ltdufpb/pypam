// Plays the samples that Python leaves in shared memory. Runs in the audio thread of the page,
// which lacks things that channel.js needs; so it receives the positions in the control array.

class Player extends AudioWorkletProcessor {
  constructor({ processorOptions: { control, sound, written, read } }) {
    super();
    this.control = new Int32Array(control);
    this.sound = new Float32Array(sound);
    Object.assign(this, { written, read });
    this.port.onmessage = () => { this.over = true; };
  }
  process(_, [[left, right = left]]) {
    const written = Atomics.load(this.control, this.written);
    let read = Atomics.load(this.control, this.read);
    for (let i = 0; i < left.length && read !== written; i++) {
      left[i] = this.sound[(read >>> 0) % this.sound.length];
      right[i] = this.sound[((read + 1) >>> 0) % this.sound.length];
      read = (read + 2) | 0;
    }
    Atomics.store(this.control, this.read, read);
    return !this.over;
  }
}
registerProcessor("player", Player);

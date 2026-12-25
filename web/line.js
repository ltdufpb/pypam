// The line being typed, as the terminal of a computer treats it: it shows each character, Backspace erases,
// and the program only receives the line after Enter. Ctrl+C interrupts and Ctrl+D ends the input.
class Line {
  constructor({ echo, send, interrupt }) { Object.assign(this, { echo, send, interrupt, typed: [] }); }
  type(text) {
    for (const char of text) {
      if (char === "\x03") { this.typed = []; this.echo("^C"); this.interrupt(); }
      else if (char === "\x04") { this.send(this.typed.join(""), !this.typed.length); this.typed = []; }
      else if (char === "\x7f") { if (this.typed.pop() !== undefined) this.echo("\b"); }
      else if (char === "\n" || char === "\r") { this.echo("\n"); this.send(this.typed.join("") + "\n", false); this.typed = []; }
      else { this.typed.push(char); this.echo(char); }
    }
  }
}
globalThis.Line = Line;

// Python, ready to run one program: used by the worker and by the tests, which run it in Node.
import { INTERRUPT, writeOutput } from "./channel.js";
import { installDom } from "./dom.js";

const encoder = new TextEncoder();
const copyOf = (proxy) => {
  const buffer = proxy.getBuffer("u8"), copy = buffer.data.slice();
  buffer.release(); proxy.destroy?.();
  return copy;
};

// Without a limit, a program could take 4 GB, and phones close the page before that. With it, Python raises MemoryError.
const MAX_MEMORY = 2 ** 30;

function limitMemory(memory) {
  const grow = memory.grow.bind(memory);
  memory.grow = (pages) => {
    if (memory.buffer.byteLength + pages * 65536 > MAX_MEMORY) throw new RangeError("the limit of a program");
    return grow(pages);
  };
}

export class Python {
  // files: address of Pyodide's folder. sources: the contents of python.json. hashSeed: decides the order of sets.
  static async load({ channel, post, loadPyodide, files, sources, fastBlit, size, hashSeed = 1 }) {
    const python = new Python();
    const dom = installDom(channel, post, { fastBlit, size });
    const pyodide = await loadPyodide({
      indexURL: files, lockFileURL: files + "pyodide-lock.json",
      env: { HOME: "/home/aluno", LANG: "pt_BR.UTF-8", MPLCONFIGDIR: "/tmp/matplotlib", PYTHONDONTWRITEBYTECODE: "1", PYTHONHASHSEED: String(hashSeed) },
    });
    Object.assign(python, { channel, post, dom, pyodide, input: [], ended: false });
    limitMemory(pyodide._module.memory);
    pyodide.canvas.setCanvas2D(dom.canvas);
    pyodide.setInterruptBuffer(channel.control.subarray(INTERRUPT, INTERRUPT + 1));
    const write = (bytes) => { writeOutput(channel, bytes); return bytes.length; };
    pyodide.setStdout({ write, isatty: true });
    pyodide.setStderr({ write, isatty: true });
    pyodide.setStdin({ read: (buffer) => python.read(buffer), isatty: true });
    for (const [name, text] of Object.entries(sources)) {
      const path = `/pypam/${name}`;
      pyodide.FS.mkdirTree(path.slice(0, path.lastIndexOf("/")));
      pyodide.FS.writeFile(path, text);
    }
    pyodide.registerJsModule("_page", {
      pump: dom.pump, sleep: dom.sleep,
      post: (text) => {
        const message = JSON.parse(text);
        if (message.type === "window") dom.useWindows();
        post(message);
      },
      send_file: (name, data) => { const copy = copyOf(data); post({ type: "file", name, data: copy }, [copy.buffer]); },
      send_recording: (data) => { const copy = copyOf(data); post({ type: "recording", data: copy }, [copy.buffer]); },
      send_picture: (data, kind) => { const copy = copyOf(data); post({ type: "picture", data: copy, kind }, [copy.buffer]); },
      // Whether the student closed the window of a game.
      asked_to_close: () => {
        if (!dom.hasOthers()) return false;
        python.keepInput();
        const asked = python.others.some((event) => event.type === "close");
        python.others = [];
        return asked;
      },
      events: () => { python.keepInput(); return JSON.stringify(python.others.splice(0)); },
      measure: dom.measure,
    });
    python.others = [];
    pyodide.runPython("import sys; sys.path.insert(0, '/pypam'); import run_program");
    return python;
  }

  // Text typed goes to the program's input; other events are for the windows of turtle and tkinter.
  keepInput() {
    for (const event of this.dom.takeEvents()) {
      if (event.type === "stdin") { if (event.text) this.input.push(encoder.encode(event.text)); if (event.end) this.input.push(null); }
      else this.others.push(event);
    }
  }

  // What Python calls to read the terminal. Waits for a line.
  read(buffer) {
    if (!buffer.length) return 0;  // The C library asks this first.
    this.keepInput();
    let told = false;
    while (!this.input.length) {
      if (Atomics.load(this.channel.control, INTERRUPT)) throw new this.pyodide.FS.ErrnoError(27);  // EINTR
      if (!told) { this.post({ type: "reading" }); told = true; }
      this.dom.sleep(this.whileReading ? 30 : 10000, true);
      this.keepInput();
      this.whileReading?.();
    }
    const first = this.input.shift();
    if (first === null) return 0;
    const size = Math.min(first.length, buffer.length);
    buffer.set(first.subarray(0, size));
    if (size < first.length) this.input.unshift(first.subarray(size));
    return size;
  }

  putFiles(files) {
    const { FS } = this.pyodide;
    FS.mkdirTree("/app"); FS.mkdirTree("/home/aluno");
    // In order of name, so that os.listdir() gives a predictable order.
    for (const { name, data } of [...files].sort((a, b) => (a.name < b.name ? -1 : 1))) {
      const path = `/app/${name}`;
      FS.mkdirTree(path.slice(0, path.lastIndexOf("/")));
      FS.writeFile(path, data);
    }
  }

  // Which packages of Pyodide the program and its own modules import.
  packagesFor(name) {
    const find = this.pyodide.globals.get("run_program").packages_for;
    return JSON.parse(find(name, JSON.stringify(this.lock ||= this.importsOf(this.pyodide.lockfile))));
  }
  importsOf(lock) {
    return Object.fromEntries(Object.entries(lock.packages).flatMap(([name, { imports }]) => imports.map((one) => [one, name])));
  }

  async loadPackages(names, onProblem) {
    if (!names.length) return true;
    const problems = [];
    await this.pyodide.loadPackage(names, { messageCallback() {}, errorCallback: (text) => problems.push(text) });
    const { fast } = this.dom.pygame;
    if (fast && !fast.ready) { fast.setStack(this.pyodide._module._malloc(fast.stackSize)); fast.ready = true; }
    // They are kept under the name for display, such as "Pillow".
    const { packages } = this.pyodide.lockfile, loaded = this.pyodide.loadedPackages;
    const missing = names.filter((name) => !(packages[name].name in loaded));
    if (missing.length) onProblem(missing, problems);
    return !missing.length;
  }

  // Runs the program until its end and returns the exit code.
  run(request) {
    const module = this.pyodide.globals.get("run_program");
    if (request.replay) return module.record(JSON.stringify(request));
    return module.run(JSON.stringify(request));
  }
}

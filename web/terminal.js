// Runs a program and shows it on the terminal.
const TERMINAL_SHOWN = 200000;      // characters

let running = null;     // the program of the page, while the student is with it
let lastRun = null;     // what the step-by-step view needs to repeat the execution
const term = byId("terminal"), termInput = byId("term-input");
const cursor = document.createElement("span");
// What the terminal shows. Finished lines go to blocks that do not change anymore: with a single text, the browser
// would arrange all of it again at each print, and games that print a lot would become slow.
const TERMINAL_BLOCK = 4000;    // characters
const termText = {
    live: document.createTextNode(""), blocks: [], length: 0,       // length: of the blocks
    get data() { return this.blocks.map((block) => block.textContent).join("") + this.live.data; },
    clear() { this.live.data = ""; this.blocks = []; this.length = 0; },
    append(text) {
        let rest = this.live.data + text;
        while (rest.length > TERMINAL_BLOCK) {      // a lot may arrive at once
            const end = (rest.lastIndexOf("\n", TERMINAL_BLOCK) + 1) || (rest.indexOf("\n") + 1);
            if (!end) break;
            const block = document.createElement("div");
            block.textContent = rest.slice(0, end);
            rest = rest.slice(end);
            this.live.before(block);
            this.blocks.push(block);
            this.length += end;
        }
        this.live.data = rest;
        while (this.blocks.length && this.length + this.live.length > TERMINAL_SHOWN) {
            const old = this.blocks.shift();
            this.length -= old.textContent.length;
            old.remove();
        }
        if (this.live.length > TERMINAL_SHOWN) this.live.deleteData(0, this.live.length - TERMINAL_SHOWN);
    },
    erase() { if (this.live.length) this.live.deleteData(this.live.length - 1, 1); },
};
cursor.className = "cursor";

// Touching the terminal opens the keyboard
term.onclick = () => { if (!String(getSelection())) termInput.focus(); };

// The hidden input holds the line typed since the last Enter. Mobile keyboards rewrite whole
// words while typing (predictive text, autocorrect) and may not report Backspace as a key, so
// instead of forwarding events, each change sends the difference from what was already sent:
// one DEL (\x7f) per removed character, then the new characters.
let sentLine = [];

function resetTermInput() {
    termInput.value = "";
    sentLine = [];
}

let typedLine = null;       // see line.js

function type(data) {
    if (running && !running.over) typedLine.type(data);
}

function syncTermInput() {
    const line = Array.from(termInput.value);
    let same = 0;
    while (same < sentLine.length && same < line.length && sentLine[same] === line[same]) same++;
    const data = "\x7f".repeat(sentLine.length - same) + line.slice(same).join("");
    if (data) type(data);
    sentLine = line;
}

termInput.oninput = syncTermInput;

termInput.onkeydown = (event) => {
    if (event.key === "Enter") {
        event.preventDefault();
        syncTermInput();
        type("\n");
        resetTermInput();
    } else if (event.ctrlKey && event.key === "c") {
        type("\x03");
        resetTermInput();
    }
};

async function start() {
    const name = current, code = encode(editor.state.doc.toString());
    // First of all, while the browser still knows that the student touched the button: iPhones
    // open the keyboard and allow sound only then
    leave();
    liveScreen.prepareSound();
    document.querySelectorAll(".run-name").forEach((label) => label.textContent = name);
    termText.clear();
    term.replaceChildren(termText.live, cursor);
    clearPictures();
    byId("replay").disabled = true;
    discardReplay();
    resetTermInput();
    showView("terminal-view");
    termInput.focus();
    if (!globalThis.crossOriginIsolated) {
        write("[Este navegador não consegue executar o PyPAM 2. Atualize-o, ou abra o PyPAM 2 por HTTPS.]");
        return cursor.remove();
    }

    await saveCurrent();
    navigator.storage?.persist?.();     // asks the browser not to erase the files
    const files = await filesFor(name, code);
    if (byId("terminal-view").style.display === "none") return;     // the student has already gone back
    lastRun = {name, files, inputs: [], seed: crypto.getRandomValues(new Uint32Array(1))[0], output: null};

    const waiting = setTimeout(() => status("Preparando o Python…"), 600);
    const run = running = engine.run({name, files, seed: lastRun.seed}, {
        output: (text) => { if (run === running) { status(""); write(text); } },
        message: (message) => {
            if (message.type === "file") {
                receiveFile(message.name, message.data);
                if (run === running && IMAGE.test(message.name)) addPicture(message.data, message.name);
                return;
            }
            if (run !== running) return;    // the student has already left this execution
            if (message.type === "started") lastRun.unrecorded = message.packages.includes("pygame-ce");
            if (["download", "started", "end", "failure"].includes(message.type)) { clearTimeout(waiting); status(""); }
            if (message.type === "download") status(`Baixando ${message.names.join(", ")} (${(message.size / 1e6).toFixed(1).replace(".", ",")} MB), só na primeira vez…`);
            else if (message.type === "missing") write(`[Não foi possível baixar ${message.names.join(", ")}. Conecte-se à internet e execute de novo. Depois disso, funciona sem internet.]\n`);
            else if (message.type === "input") lastRun.inputs.push(message.line);
            else if (message.type === "picture") addPicture(message.data);
            else if (message.type === "reading") { liveScreen.asking(true); if (!liveScreen.has() || document.activeElement !== byId("screen-canvas")) termInput.focus(); }
            else if (message.type === "failure") finish(`[O Python parou: ${message.text}]`);
            else if (message.type === "end") finish(`[Status: ${message.code}]`);
            else if (liveScreen.message(message) && ["screen", "window"].includes(message.type)) byId("terminal-view").classList.add("with-screen");
        },
    });
    function finish(text) {
        lastRun.output = termText.data;
        lastRun.finished = true;
        write(`\n\n${text}`);
        cursor.remove();
        byId("replay").disabled = lastRun.unrecorded;
        byId("replay").title = lastRun.unrecorded ? "O passo a passo não funciona com jogos em pygame" : "";
        termInput.blur();
        liveScreen.end();
    }
    typedLine = new Line({
        echo: write,
        send: (text, end) => { liveScreen.asking(false); engine.send(run, {type: "stdin", text, end}); },
        interrupt: () => engine.interrupt(run),
    });
    liveScreen.open(run);
}

// The program in its last version, with the other files of the student.
async function filesFor(name, code) {
    const files = (await listFiles()).filter((file) => file.name !== name).map(({name: other, data}) => ({name: other, data}));
    return [...files, {name, data: code}];
}

// A temporary message at the end of the terminal, which is not part of the program's output
const statusLine = document.createElement("div");
statusLine.className = "status";
function status(text) {
    statusLine.textContent = text;
    if (text) term.append(statusLine); else statusLine.remove();
}

// Adds text to the terminal; a backspace erases the last character
function write(text) {
    text = text.slice(-TERMINAL_SHOWN);
    let shownText = "";
    if (!/[\r\b\x7f]/.test(text)) shownText = text;
    else for (const char of text) {
        if (char === "\r") continue;
        if (char !== "\b" && char !== "\x7f") shownText += char;
        else if (shownText) shownText = shownText.slice(0, -1);
        else termText.erase();
    }
    termText.append(shownText);
    term.scrollTop = term.scrollHeight;
}

function leave() {
    const run = running;
    running = null;
    status("");
    liveScreen.close();
    byId("terminal-view").classList.remove("with-screen");
    if (run) engine.stop(run);
}

function back() {
    leave();
    discardReplay();
    clearPictures();
    showView("editor-view");
}

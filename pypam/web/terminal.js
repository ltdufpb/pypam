// Runs a program and shows it on the terminal.
const TERMINAL_SHOWN = 200000;      // characters

let ws = null;
let lastRun = null;     // what the step-by-step view needs to repeat the execution
const term = byId("terminal"), termInput = byId("term-input");
const termText = document.createTextNode(""), cursor = document.createElement("span");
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

function type(data) {
    if (ws && ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify({t: "in", d: data}));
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
    const name = current, code = editor.state.doc.toString();
    // First of all, while the browser still knows that the student touched the button: iPhones
    // open the keyboard only then
    leave();
    document.querySelectorAll(".run-name").forEach((label) => label.textContent = name);
    termText.data = "";
    term.replaceChildren(termText, cursor);
    clearPictures();
    byId("replay").disabled = true;
    discardReplay();
    resetTermInput();
    showView("terminal-view");
    termInput.focus();

    await saveCurrent();
    navigator.storage?.persist?.();     // asks the browser not to erase the files
    const files = (await listFiles()).filter((file) => file.name !== name).map((file) => ({name: file.name, d: toBase64(file.data)}));
    if (byId("terminal-view").style.display === "none") return;     // the student has already gone back
    lastRun = {name, code, files, inputs: [], seed: null, output: null};

    const socket = ws = new WebSocket(`${location.protocol === "https:" ? "wss:" : "ws:"}//${location.host}/ws`);
    let ended = false;
    socket.onopen = () => socket.send(JSON.stringify({name, code, files}));
    socket.onmessage = (event) => {
        if (socket !== ws) return;      // the student has already left this execution
        const message = JSON.parse(event.data);
        if (message.t === "out") write(message.d);
        else if (message.t === "start") lastRun.seed = message.seed;
        else if (message.t === "input") lastRun.inputs.push(message.d);
        else if (message.t === "pic") addPicture(fromBase64(message.d));
        else if (message.t === "file") {
            const data = fromBase64(message.d);
            receiveFile(message.name, data);
            if (IMAGE.test(message.name)) addPicture(data, message.name);
        } else if (message.t === "auth_error") {
            leave();
            showLogin();
        } else if (message.t === "end") {
            ended = true;
            lastRun.output = termText.data;
            write(`\n\n[Status: ${message.c}]`);
            cursor.remove();
            byId("replay").disabled = lastRun.seed === null;
            termInput.blur();
            socket.close();
        }
    };
    socket.onclose = () => {
        if (socket !== ws || ended) return;
        write("\n\n[Conexão perdida. Verifique a internet e execute de novo.]");
        cursor.remove();
    };
}

// Adds text to the terminal; a backspace erases the last character
function write(text) {
    let shownText = "";
    for (const char of text) {
        if (char === "\r") continue;
        if (char !== "\b" && char !== "\x7f") shownText += char;
        else if (shownText) shownText = shownText.slice(0, -1);
        else if (termText.length) termText.deleteData(termText.length - 1, 1);
    }
    termText.appendData(shownText);
    if (termText.length > TERMINAL_SHOWN) termText.deleteData(0, termText.length - TERMINAL_SHOWN);
    term.scrollTop = term.scrollHeight;
}

function leave() {
    const socket = ws;
    ws = null;
    if (socket) socket.close();
}

function back() {
    leave();
    discardReplay();
    clearPictures();
    showView("editor-view");
}

// The student's files. They stay in this browser (IndexedDB), separated by user because
// computers are shared, and go to the server only while a program runs.
const MAX_BYTES = 5 * 1024 * 1024;
const TEXT_SHOWN = 500 * 1024;
const IMAGE = /\.(png|jpe?g|gif|svg|webp)$/i;
const FIRST_FILE = "programa.py";

let database = null;
let current = null;     // name of the file in the editor

function openDatabase() {
    database ??= new Promise((resolve, reject) => {
        const request = indexedDB.open("pypam", 1);
        request.onupgradeneeded = () => request.result.createObjectStore("files", {keyPath: ["user", "name"]});
        request.onsuccess = () => resolve(request.result);
        request.onerror = () => reject(request.error);
    });
    return database;
}

async function withFiles(mode, action) {
    const transaction = (await openDatabase()).transaction("files", mode);
    const request = action(transaction.objectStore("files"));
    return new Promise((resolve, reject) => {
        transaction.oncomplete = () => resolve(request.result);
        transaction.onerror = transaction.onabort = () => reject(transaction.error || request.error);
    });
}

const listFiles = () => withFiles("readonly", (files) => files.getAll(IDBKeyRange.bound([user], [user, []])));
const readFile = (name) => withFiles("readonly", (files) => files.get([user, name]));
const deleteFile = (name) => withFiles("readwrite", (files) => files.delete([user, name]));

async function writeFile(name, data) {
    try {
        await withFiles("readwrite", (files) => files.put({user, name, data, modified: Date.now()}));
        return true;
    } catch (error) {
        alert(`Não foi possível guardar "${name}" neste aparelho.`);
        return false;
    }
}

const encode = (text) => new TextEncoder().encode(text);
const isProgram = (name) => name.toLowerCase().endsWith(".py");

function asText(data) {
    try {
        return data.length <= TEXT_SHOWN ? new TextDecoder("utf-8", {fatal: true}).decode(data) : null;
    } catch (error) {
        return null;
    }
}

function toBase64(data) {
    let text = "";
    for (let start = 0; start < data.length; start += 0x8000) text += String.fromCharCode(...data.subarray(start, start + 0x8000));
    return btoa(text);
}

const fromBase64 = (text) => Uint8Array.from(atob(text), (char) => char.charCodeAt(0));

function validName(name) {
    return name && !name.startsWith(".") && !/[\/\\\x00-\x1f\x7f]/.test(name) && encode(name).length <= 120;
}

// The file in the editor

let saving = null;

function scheduleSave() {
    clearTimeout(saving);
    saving = setTimeout(saveCurrent, 400);
}

async function saveCurrent() {
    if (!saving) return;
    clearTimeout(saving);
    saving = null;
    await writeFile(current, encode(editor.state.doc.toString()));
}

addEventListener("pagehide", saveCurrent);
document.addEventListener("visibilitychange", () => { if (document.hidden) saveCurrent(); });

function edit(name, text) {
    current = name;
    localStorage.setItem(`pypam_file:${user}`, name);
    setEditorText(text);
    byId("file-name").textContent = name;
    byId("run").disabled = !isProgram(name);
    byId("run").textContent = isProgram(name) ? "▶ EXECUTAR" : "Abra um programa .py para executar";
}

async function openLastFile() {
    const files = await listFiles();
    const programs = files.filter((file) => isProgram(file.name)).sort((a, b) => b.modified - a.modified);
    const file = files.find((item) => item.name === localStorage.getItem(`pypam_file:${user}`)) || programs[0];
    const text = file && asText(file.data);
    if (typeof text === "string") return edit(file.name, text);
    if (!files.some((item) => item.name === FIRST_FILE)) await writeFile(FIRST_FILE, new Uint8Array());
    edit(FIRST_FILE, asText((await readFile(FIRST_FILE)).data) ?? "");
}

async function openFile(name) {
    const file = await readFile(name);
    if (IMAGE.test(name)) return enlarge(URL.createObjectURL(new Blob([file.data], {type: imageType(name)})));
    const text = asText(file.data);
    if (text === null) return alert("Este arquivo não é um texto. Os seus programas podem abri-lo.");
    await saveCurrent();
    edit(name, text);
    closeSheet();
}

// A file saved by a program, which replaces the one with the same name
async function receiveFile(name, data) {
    if (await writeFile(name, data) && name === current) edit(name, asText(data) ?? "");
}

// The list of files

async function openSheet() {
    await saveCurrent();
    await showList();
    byId("sheet").hidden = false;
}

function closeSheet() { byId("sheet").hidden = true; }

byId("sheet").onclick = (event) => { if (event.target === byId("sheet")) closeSheet(); };

function shownSize(bytes) {
    if (bytes < 1024) return `${bytes} B`;
    return bytes < 1024 * 1024 ? `${Math.round(bytes / 1024)} KB` : `${(bytes / 1024 / 1024).toFixed(1).replace(".", ",")} MB`;
}

function button(label, title, action, className = "") {
    const made = document.createElement("button");
    made.className = `header-btn ${className}`;
    made.title = title;
    made.setAttribute("aria-label", title);
    made.append(...[label].flat());
    made.onclick = action;
    return made;
}

function span(text) {
    const made = document.createElement("span");
    made.textContent = text;
    return made;
}

async function showList() {
    const files = (await listFiles()).sort((a, b) => isProgram(b.name) - isProgram(a.name) || a.name.localeCompare(b.name));
    byId("file-list").replaceChildren(...files.map(({name, data}) => {
        const item = document.createElement("li");
        item.classList.toggle("current", name === current);
        item.append(button([span(name), span(shownSize(data.length))], `Abrir ${name}`, () => openFile(name), "open"),
            button("✎", `Renomear ${name}`, () => renameFile(name)),
            button("⤓", `Baixar ${name}`, () => download(name)),
            button("✕", `Excluir ${name}`, () => removeFile(name)));
        return item;
    }));
    const used = files.reduce((total, file) => total + file.data.length, 0);
    byId("sheet-note").textContent = `${shownSize(used)} de 5 MB. Os arquivos ficam só neste aparelho e neste navegador, ` +
        "que pode apagá-los depois de um tempo sem uso. Baixe os importantes.";
}

function askName(message, suggestion) {
    const name = (prompt(message, suggestion) || "").trim();
    if (!name) return null;
    if (validName(name)) return name;
    alert("Nome inválido. Não use barras nem comece com ponto.");
    return null;
}

async function newFile() {
    let name = askName("Nome do novo programa:", "");
    if (!name) return;
    if (!name.includes(".")) name += ".py";
    if (await readFile(name)) return alert(`"${name}" já existe.`);
    await saveCurrent();
    if (!await writeFile(name, new Uint8Array())) return;
    edit(name, "");
    closeSheet();
    editor.focus();
}

async function renameFile(name) {
    const renamed = askName("Novo nome:", name);
    if (!renamed || renamed === name) return;
    if (await readFile(renamed)) return alert(`"${renamed}" já existe.`);
    const {data} = await readFile(name);
    if (!await writeFile(renamed, data)) return;
    await deleteFile(name);
    if (name === current) edit(renamed, asText(data) ?? "");
    showList();
}

async function removeFile(name) {
    if (!confirm(`Excluir "${name}"?`)) return;
    await deleteFile(name);
    if (name === current) await openLastFile();
    showList();
}

async function download(name) {
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([(await readFile(name)).data], {type: "application/octet-stream"}));
    link.download = name;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 60000);
}

byId("upload").onchange = async (event) => {
    const chosen = [...event.target.files];
    event.target.value = "";
    for (const file of chosen) {
        const files = await listFiles();
        const used = files.reduce((total, item) => total + (item.name === file.name ? 0 : item.data.length), 0);
        if (!validName(file.name)) alert(`O nome "${file.name}" não é aceito. Renomeie o arquivo e envie de novo.`);
        else if (used + file.size > MAX_BYTES) alert(`"${file.name}" não cabe: o limite para todos os arquivos é de 5 MB.`);
        else if (!files.some((item) => item.name === file.name) || confirm(`Substituir "${file.name}"?`)) {
            await receiveFile(file.name, new Uint8Array(await file.arrayBuffer()));
        }
    }
    navigator.storage?.persist?.();     // asks the browser not to erase the files
    showList();
};

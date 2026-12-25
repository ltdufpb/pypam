// The student's files. They stay in this browser (IndexedDB) and never leave the device.
// The name of a file includes its folders: "jogo/imagens/1.png".
const MAX_BYTES = 100 * 1024 * 1024, MAX_FILES = 3000;
const TEXT_SHOWN = 500 * 1024;
const IMAGE = /\.(png|jpe?g|gif|svg|webp)$/i;
const FIRST_FILE = "programa.py";

let database = null;
let current = null;     // name of the file in the editor
let folder = "";        // the one shown in the list: "" or "jogo/"

function openDatabase() {
    database ??= new Promise((resolve, reject) => {
        const request = indexedDB.open("pypam2", 1);
        request.onupgradeneeded = () => request.result.createObjectStore("files", {keyPath: "name"});
        request.onsuccess = () => resolve(request.result);
        request.onerror = () => reject(request.error);
    });
    return database;
}

async function withFiles(mode, action) {
    const transaction = (await openDatabase()).transaction("files", mode);
    const request = action(transaction.objectStore("files"));
    return new Promise((resolve, reject) => {
        transaction.oncomplete = () => resolve(request?.result);
        transaction.onerror = transaction.onabort = () => reject(transaction.error || request?.error);
    });
}

const listFiles = () => withFiles("readonly", (files) => files.getAll());
const readFile = (name) => withFiles("readonly", (files) => files.get(name));
const deleteFile = (name) => withFiles("readwrite", (files) => files.delete(name));

async function writeFiles(items) {
    try {
        await withFiles("readwrite", (files) => { items.forEach(({name, data}) => files.put({name, data, modified: Date.now()})); });
        return true;
    } catch (error) {
        alert(`Não foi possível guardar "${items[0].name}" neste aparelho.`);
        return false;
    }
}
const writeFile = (name, data) => writeFiles([{name, data}]);

const encode = (text) => new TextEncoder().encode(text);
const isProgram = (name) => name.toLowerCase().endsWith(".py");

function asText(data) {
    try {
        return data.length <= TEXT_SHOWN ? new TextDecoder("utf-8", {fatal: true}).decode(data) : null;
    } catch (error) {
        return null;
    }
}

function validName(name) {
    return name && encode(name).length <= 250 && !/[\\\x00-\x1f\x7f]/.test(name) && name.split("/").every((part) => part.trim() && !part.startsWith("."));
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
    localStorage.setItem("pypam2_file", name);
    setEditorText(text);
    byId("file-name").textContent = name;
    byId("run").disabled = !isProgram(name);
    byId("run").textContent = isProgram(name) ? "▶ EXECUTAR" : "Abra um programa .py para executar";
}

async function openLastFile() {
    const files = await listFiles();
    const programs = files.filter((file) => isProgram(file.name)).sort((a, b) => b.modified - a.modified);
    const file = files.find((item) => item.name === localStorage.getItem("pypam2_file")) || programs[0];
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
    if (typeof name !== "string" || !validName(name) || !(data instanceof Uint8Array)) return;
    const others = (await listFiles()).filter((file) => file.name !== name);
    if (others.length >= MAX_FILES || others.reduce((total, file) => total + file.data.length, data.length) > MAX_BYTES) {
        return alert(`"${name}" não foi guardado: o limite para todos os arquivos é de ${MAX_BYTES / 2 ** 20} MB.`);
    }
    if (await writeFile(name, data) && name === current) edit(name, asText(data) ?? "");
}

// The list of files

async function openSheet() {
    await saveCurrent();
    folder = current.slice(0, current.lastIndexOf("/") + 1);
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
    const files = await listFiles(), folders = new Map(), here = [];
    for (const file of files) {
        if (!file.name.startsWith(folder)) continue;
        const rest = file.name.slice(folder.length), slash = rest.indexOf("/");
        if (slash < 0) here.push(file);
        else {
            const name = rest.slice(0, slash + 1);
            folders.set(name, (folders.get(name) || 0) + file.data.length);
        }
    }
    if (folder && !here.length && !folders.size) return openFolder("");     // its last file was removed
    here.sort((a, b) => isProgram(b.name) - isProgram(a.name) || a.name.localeCompare(b.name));
    const rows = [...folders].sort(([a], [b]) => a.localeCompare(b)).map(([name, size]) => {
        const path = folder + name, item = document.createElement("li");
        item.append(button([span(`📁 ${name.slice(0, -1)}`), span(shownSize(size))], `Abrir a pasta ${name}`, () => openFolder(path), "open"),
            button("⤓", `Baixar a pasta ${name}`, () => downloadFolder(path)),
            button("✕", `Excluir a pasta ${name}`, () => removeFolder(path)));
        return item;
    });
    rows.push(...here.map(({name, data}) => {
        const item = document.createElement("li");
        item.classList.toggle("current", name === current);
        item.append(button([span(name.slice(folder.length)), span(shownSize(data.length))], `Abrir ${name}`, () => openFile(name), "open"),
            button("✎", `Renomear ${name}`, () => renameFile(name)),
            button("⤓", `Baixar ${name}`, () => download(name)),
            button("✕", `Excluir ${name}`, () => removeFile(name)));
        return item;
    }));
    byId("file-list").replaceChildren(...rows);
    byId("folder-path").replaceChildren(...(folder ? [button("← Voltar", "Voltar à pasta anterior", () => openFolder(folder.replace(/[^/]*\/$/, ""))), span(folder.slice(0, -1))] : []));
    const used = files.reduce((total, file) => total + file.data.length, 0);
    byId("sheet-note").textContent = `${shownSize(used)} de ${MAX_BYTES / 2 ** 20} MB. Os arquivos ficam só neste aparelho e neste navegador. Baixe os importantes.`;
}

function openFolder(path) {
    folder = path;
    return showList();
}

function askName(message, suggestion) {
    const name = (prompt(message, suggestion) || "").trim();
    if (!name) return null;
    if (validName(name)) return name;
    alert("Nome inválido. Não comece com ponto.");
    return null;
}

async function newFile() {
    let name = askName("Nome do novo programa:", "");
    if (!name) return;
    if (!name.includes(".")) name += ".py";
    name = folder + name;
    if (await readFile(name)) return alert(`"${name}" já existe.`);
    await saveCurrent();
    if (!await writeFile(name, new Uint8Array())) return;
    edit(name, "");
    closeSheet();
    editor.focus();
}

async function renameFile(name) {
    let renamed = askName("Novo nome:", name.slice(folder.length));
    if (!renamed) return;
    renamed = folder + renamed;
    if (renamed === name) return;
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

async function removeFolder(path) {
    const names = (await listFiles()).map((file) => file.name).filter((name) => name.startsWith(path));
    if (!confirm(`Excluir a pasta "${path.slice(0, -1)}" e ${names.length === 1 ? "seu arquivo" : `seus ${names.length} arquivos`}?`)) return;
    await withFiles("readwrite", (files) => { names.forEach((name) => files.delete(name)); });
    if (current.startsWith(path)) await openLastFile();
    showList();
}

function save(name, data) {
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([data], {type: "application/octet-stream"}));
    link.download = name.split("/").pop();
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 60000);
}
const download = async (name) => save(name, (await readFile(name)).data);
const downloadFolder = async (path) => save(`${path.slice(0, -1).split("/").pop()}.zip`,
    makeZip((await listFiles()).filter((file) => file.name.startsWith(path)).map((file) => ({name: file.name.slice(folder.length), data: file.data}))));

// Receives files, folders and ZIP files, which become folders.
async function receiveUpload(chosen) {
    const hidden = ({name}) => name.split("/").some((part) => part.startsWith(".") || part === "__pycache__" || part === "__MACOSX");
    const received = [];
    for (const file of chosen) {
        const path = file.webkitRelativePath || file.name, data = new Uint8Array(await file.arrayBuffer());
        if (!/\.zip$/i.test(path)) { received.push({name: path, data}); continue; }
        try {
            const inside = (await openZip(data, MAX_BYTES)).filter((item) => !hidden(item)), tops = new Set(inside.map(({name}) => name.split("/")[0]));
            // Files loose in the ZIP go to a folder with its name.
            const base = tops.size === 1 && inside.every(({name}) => name.includes("/")) ? "" : `${file.name.replace(/\.zip$/i, "")}/`;
            received.push(...inside.map(({name, data: content}) => ({name: base + name, data: content})));
        } catch (error) {
            alert(`Não foi possível abrir "${file.name}": ${error.message}`);
        }
    }
    const accepted = received.filter((item) => !hidden(item)).map(({name, data}) => ({name: folder + name, data}));
    const refused = accepted.find(({name}) => !validName(name));
    if (refused) return alert(`O nome "${refused.name}" não é aceito. Renomeie o arquivo e envie de novo.`);
    if (!accepted.length) return;
    const files = await listFiles(), names = new Set(accepted.map(({name}) => name)), replaced = files.filter((file) => names.has(file.name));
    const kept = files.filter((file) => !names.has(file.name)), size = [...kept, ...accepted].reduce((total, {data}) => total + data.length, 0);
    if (size > MAX_BYTES) return alert(`Não cabe: o limite para todos os arquivos é de ${MAX_BYTES / 2 ** 20} MB.`);
    if (kept.length + accepted.length > MAX_FILES) return alert(`Não cabe: o limite é de ${MAX_FILES} arquivos.`);
    if (replaced.length && !confirm(replaced.length === 1 ? `Substituir "${replaced[0].name}"?` : `Substituir ${replaced.length} arquivos com os mesmos nomes?`)) return;
    if (!await writeFiles(accepted)) return;
    navigator.storage?.persist?.();     // asks the browser not to erase the files
    const mine = accepted.find(({name}) => name === current);
    if (mine) edit(current, asText(mine.data) ?? "");
    // A project opens at its main program.
    const project = accepted.length > 1 && accepted.filter(({name}) => /(^|\/)(main|__main__)\.py$/.test(name)).sort((a, b) => a.name.length - b.name.length)[0];
    if (project) return openFile(project.name);
    return showList();
}

for (const id of ["upload", "upload-directory"]) {
    byId(id).onchange = async (event) => {
        const chosen = [...event.target.files];
        event.target.value = "";
        await saveCurrent();
        await receiveUpload(chosen);
    };
}

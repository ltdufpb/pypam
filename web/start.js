// Connects the buttons and opens the last file.
const BUTTONS = {
    "file-button": openSheet, "clear": clearEditor, "run": start, "back": back, "replay": openReplay, "replay-back": closeReplay,
    "new-file": newFile, "upload-file": () => byId("upload").click(), "upload-folder": () => byId("upload-directory").click(), "close-sheet": closeSheet,
};
for (const [id, action] of Object.entries(BUTTONS)) byId(id).onclick = () => action();
// Phones have no folders to send; their browsers show the option but it does nothing.
if (matchMedia("(pointer: coarse)").matches) byId("upload-folder").hidden = true;

openLastFile().then(() => showView("editor-view"));

// The views. The other scripts of the page use `byId` and `showView`.
const byId = (id) => document.getElementById(id);

function showView(id) {
    document.querySelectorAll(".view-container").forEach((view) => view.style.display = "none");
    byId(id).style.display = "flex";
    // The editor measures its size again after being hidden
    if (id === "editor-view") setTimeout(() => editor.requestMeasure(), 10);
}

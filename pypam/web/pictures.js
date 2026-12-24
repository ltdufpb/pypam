// The panel with the pictures that a program creates, below the terminal.
let pictures = [];      // {url, name}
let shown = 0;
let enlarged = false;       // whether the viewer has the picture of the panel

const imageType = (name) => `image/${name.split(".").pop().toLowerCase().replace("jpg", "jpeg").replace("svg", "svg+xml")}`;

function clearPictures() {
    pictures.forEach((picture) => URL.revokeObjectURL(picture.url));
    pictures = [];
    byId("pictures").hidden = true;
}

function addPicture(data, name = "") {
    // Follows the newest one, unless the student went back to see another
    const follow = !pictures.length || shown === pictures.length - 1;
    pictures.push({url: URL.createObjectURL(new Blob([data], {type: name ? imageType(name) : "image/png"})), name});
    showPicture(follow ? pictures.length - 1 : shown);
}

function showPicture(index) {
    shown = index;
    byId("pictures").hidden = false;
    byId("picture").src = pictures[index].url;
    byId("picture-count").textContent = `${index + 1} de ${pictures.length}` + (pictures[index].name ? ` · ${pictures[index].name}` : "");
    byId("picture-previous").disabled = index === 0;
    byId("picture-next").disabled = index === pictures.length - 1;
    if (enlarged) byId("viewer").firstElementChild.src = pictures[index].url;
}

function enlarge(url) {
    byId("viewer").firstElementChild.src = url;
    byId("viewer").hidden = false;
}

function closeViewer() {
    byId("viewer").hidden = true;
    enlarged = false;
}

function movePicture(step) {
    if (pictures[shown + step]) showPicture(shown + step);
}

byId("picture-previous").onclick = () => movePicture(-1);
byId("picture-next").onclick = () => movePicture(1);
byId("picture").onclick = () => {
    enlarge(pictures[shown].url);
    enlarged = true;
};
byId("viewer").onclick = closeViewer;

// Arrow keys. The step-by-step view has its own, and text being typed for the program needs
// them to move the cursor.
addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !byId("viewer").hidden) return closeViewer();
    const step = {ArrowLeft: -1, ArrowRight: 1}[event.key];
    if (!step || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
    if (byId("terminal-view").style.display === "none" || !pictures.length || (termInput.value && !enlarged)) return;
    event.preventDefault();
    movePicture(step);
});

// Swipe: to the left shows the next picture, as in a gallery. With two fingers, or in a picture
// that was zoomed in, the movement is the browser's.
const zoomed = () => (window.visualViewport?.scale || 1) > 1.01;

for (const area of [byId("pictures"), byId("viewer")]) {
    let from = null;
    area.addEventListener("touchstart", (event) => {
        from = event.touches.length === 1 && !zoomed() ? event.touches[0] : null;
    }, {passive: true});
    area.addEventListener("touchend", (event) => {
        if (!from || (area === byId("viewer") && !enlarged)) return;
        const to = event.changedTouches[0], across = to.clientX - from.clientX, down = to.clientY - from.clientY;
        from = null;
        if (Math.abs(across) > 40 && Math.abs(across) > 1.5 * Math.abs(down)) movePicture(across < 0 ? 1 : -1);
    }, {passive: true});
    area.addEventListener("touchcancel", () => { from = null; }, {passive: true});
}

window.visualViewport?.addEventListener("resize", () => byId("viewer").classList.toggle("zoomed", zoomed()));

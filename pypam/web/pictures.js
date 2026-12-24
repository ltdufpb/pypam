// The panel with the pictures that a program creates, below the terminal.
let pictures = [];      // {url, name}
let shown = 0;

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
}

function enlarge(url) {
    byId("viewer").firstElementChild.src = url;
    byId("viewer").hidden = false;
}

byId("picture-previous").onclick = () => showPicture(shown - 1);
byId("picture-next").onclick = () => showPicture(shown + 1);
byId("picture").onclick = () => enlarge(pictures[shown].url);
byId("viewer").onclick = () => { byId("viewer").hidden = true; };

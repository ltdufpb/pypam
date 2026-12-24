// Views and login. The other files of the student page use `user` and `showView`.
var user = null;
var byId = (id) => document.getElementById(id);

function showView(id) {
    document.querySelectorAll(".view-container").forEach((view) => view.style.display = "none");
    byId(id).style.display = "flex";
    // The editor measures its size again after being hidden
    if (id === "editor-view") setTimeout(() => editor.requestMeasure(), 10);
}

function showLogin() {
    user = null;
    discardReplay();
    byId("username").value = "";
    byId("password").value = "";
    byId("error-msg").innerText = "";
    showView("login-view");
}

async function doLogin() {
    var username = byId("username").value.trim(), password = byId("password").value;
    if (!username || !password) return;
    try {
        var response = await fetch("/login", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({username, password}),
        });
        var data = await response.json();
        if (data.success) await initApp();
        else byId("error-msg").innerText = data.msg || "Usuário ou senha inválidos.";
    } catch (error) {
        byId("error-msg").innerText = "Erro de conexão.";
    }
}

async function doLogout() {
    if (!confirm("Deseja realmente sair?")) return;
    await saveCurrent();
    await fetch("/logout", {method: "POST"});
    closeSheet();
    showLogin();
}

async function initApp() {
    var data = {};
    try {
        data = await (await fetch("/me")).json();
    } catch (error) { /* without connection, the login explains it */ }
    if (!data.authenticated) return showLogin();
    user = data.username;
    await openLastFile();
    showView("editor-view");
}

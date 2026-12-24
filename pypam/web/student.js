var ws, term=document.getElementById("terminal"), termInput=document.getElementById("term-input"), editor;

function showView(id) {
    document.querySelectorAll(".view-container").forEach(d => d.style.display = "none");
    var target = document.getElementById(id);
    target.style.display = "flex";
    var u = localStorage.getItem("pypam_u");
    // Update all username labels in headers
    if(u) { target.querySelectorAll(".user-display").forEach(el => el.innerText = u); }
    // The editor measures its size again after being hidden (it may not be created yet)
    if(id === "editor-view" && editor) setTimeout(() => editor.requestMeasure(), 10);
    // Focus terminal proxy on mobile
    if(id === "terminal-view") setTimeout(() => termInput.focus(), 50);
}

// Clicking the terminal area focuses the hidden input to show the keyboard
term.onclick = () => termInput.focus();

// Terminal input: the hidden input holds the line typed since the last Enter. Mobile keyboards
// rewrite whole words while typing (predictive text, autocorrect) and may not report Backspace
// as a key, so instead of forwarding events, each change sends the difference from what was
// already sent: one DEL (\x7f) per removed character, then the new characters.
var sentLine = [];

function resetTermInput() {
    termInput.value = "";
    sentLine = [];
}

function syncTermInput() {
    if(!ws || ws.readyState!==1) return;
    var line = Array.from(termInput.value);
    var same = 0;
    while(same < sentLine.length && same < line.length && sentLine[same] === line[same]) same++;
    var data = "\x7f".repeat(sentLine.length - same) + line.slice(same).join("");
    if(data) ws.send(JSON.stringify({t:"in", d:data}));
    sentLine = line;
}

termInput.oninput = syncTermInput;

termInput.onkeydown = (e) => {
    if(!ws || ws.readyState!==1) return;
    if(e.key === "Enter") {
        e.preventDefault();
        syncTermInput();
        ws.send(JSON.stringify({t:"in",d:"\n"}));
        resetTermInput();
    }
    else if(e.ctrlKey && e.key === "c") {
        ws.send(JSON.stringify({t:"in",d:"\x03"}));
        resetTermInput();
    }
};

async function doLogin() {
    var u = document.getElementById("username").value.trim();
    var p = document.getElementById("password").value;
    if(!u || !p) return;
    try {
        var res = await fetch("/login", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({username: u, password: p})
        });
        var data = await res.json();
        if(data.success) {
            // We no longer store passwords. The session cookie handles auth.
            localStorage.setItem("pypam_u", u);
            initApp();
        } else { document.getElementById("error-msg").innerText = data.msg || "Usuário ou senha inválidos."; }
    } catch(e) { document.getElementById("error-msg").innerText = "Erro de conexão."; }
}

async function doLogout() {
    if(confirm("Deseja realmente sair?")) {
        await fetch("/logout", {method: "POST"});
        localStorage.removeItem("pypam_u");
        document.getElementById("username").value = "";
        document.getElementById("password").value = "";
        showView("login-view");
    }
}

function clearEditor() {
    if(confirm("Deseja realmente limpar todo o código?")) {
        editor.dispatch({changes: {from: 0, to: editor.state.doc.length, insert: ""}});
    }
}

async function initApp() {
    try {
        var res = await fetch("/me");
        var data = await res.json();
        if(data.authenticated) {
            localStorage.setItem("pypam_u", data.username);
            showView("editor-view");
        } else {
            localStorage.removeItem("pypam_u");
            document.getElementById("username").value = "";
            document.getElementById("password").value = "";
            showView("login-view");
        }
    } catch(e) { showView("login-view"); }
}

function start(){
    var code = editor.state.doc.toString();
    showView("terminal-view");
    term.innerHTML=""; term.focus();
    resetTermInput();
    
    var proto=location.protocol==="https:"?"wss:":"ws:";
    ws=new WebSocket(proto+"//"+location.host+"/ws");
    
    ws.onopen=function(){ 
        addCursor(); 
        // We only send the code; credentials are in the session cookie.
        ws.send(JSON.stringify({code:code})); 
    };
    
    ws.onmessage=function(e){
        var m=JSON.parse(e.data);
        if(m.t==="out") processTermData(m.d);
        else if(m.t==="auth_error"){
            ws.close(); ws=null;
            localStorage.removeItem("pypam_u");
            document.getElementById("username").value = "";
            document.getElementById("password").value = "";
            showView("login-view");
        }
        else if(m.t==="end"){
            append("\n\n[Status: "+m.c+"]");
            removeCursor();
            ws.close();
        }
    };
}

// Process terminal output, manually handling backspace characters
function processTermData(text) {
    text = text.replace(/\r/g, "");
    for (var i = 0; i < text.length; i++) {
        var char = text[i];
        if (char === "\b" || char === "\x08" || char === "\x7f") { removeLast(); } 
        else { appendChar(char); }
    }
    term.scrollTop = term.scrollHeight;
}

function appendChar(char){ 
    var c = document.getElementById("cur"); 
    c.parentNode.insertBefore(document.createTextNode(char), c); 
}

function append(txt) { processTermData(txt); }

function removeLast(){
    var c = document.getElementById("cur");
    while (c.previousSibling) {
        var node = c.previousSibling;
        if (node.nodeType === 3) { 
            if (node.length > 0) { node.deleteData(node.length - 1, 1); return; } 
            else { node.remove(); }
        } else { return; }
    }
}

function back(){ if(ws){ws.close();ws=null;} showView("editor-view"); }

function addCursor(){ 
    var c=document.createElement("span"); 
    c.className="cursor"; 
    c.id="cur"; 
    term.appendChild(c); 
}

function removeCursor(){ 
    var c=document.getElementById("cur"); 
    if(c)c.remove(); 
}

initApp();

var admin_u, editing_u = null;

async function doAdminLogin() {
    var u = document.getElementById("username").value.trim(), p = document.getElementById("password").value;
    var res = await fetch("/admin/login", {
        method: "POST", headers: {"Content-Type": "application/json"},
        body: JSON.stringify({username: u, password: p})
    });
    var data = await res.json();
    if(data.success) {
        admin_u = u;
        document.getElementById("admin-login").style.display = "none";
        document.getElementById("container").style.display = "block";
        loadUsers();
    } else document.getElementById("error-msg").innerText = data.msg || "Administrador inválido.";
}

async function loadUsers() {
    var res = await fetch("/admin/get_users", {
        method: "POST", 
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({})
    });
    var data = await res.json();
    if(data.success) renderUsers(data.users);
}

function renderUsers(users) {
    var list = document.getElementById("user-list");
    list.innerHTML = "";
    users.forEach(u => {
        let div = document.createElement("div");
        div.className = "user-card";
        // Create elements securely to prevent XSS
        let info = document.createElement("div");
        info.className = "user-info";
        info.innerText = u; // Safe text content

        let actions = document.createElement("div");
        actions.className = "user-actions";
        actions.innerHTML = `
            <button class="btn btn-primary" style="padding:8px 12px" onclick="openModal('${u}')">Editar</button>
            <button class="btn btn-danger" style="padding:8px 12px" onclick="deleteUser('${u}')">✕</button>
        `;
        
        div.appendChild(info);
        div.appendChild(actions);
        list.appendChild(div);
    });
}

function openModal(u = null) {
    editing_u = u;
    document.getElementById("modal").style.display = "flex";
    document.getElementById("m_u").value = u || "";
    document.getElementById("m_p").value = "";
    if(u) {
        document.getElementById("modal-title").innerText = "Editar Estudante";
        document.getElementById("modal-desc").innerText = "Deixe a senha em branco para manter a atual.";
    } else {
        document.getElementById("modal-title").innerText = "Novo Estudante";
        document.getElementById("modal-desc").innerText = "Admin: entregue o dispositivo para o estudante.";
    }
}

function closeModal() { document.getElementById("modal").style.display = "none"; }

async function handleModalSave() {
    var u = document.getElementById("m_u").value.trim(), p = document.getElementById("m_p").value;
    if(!u || (!editing_u && !p)) return;
    var res = await fetch("/admin/save_user", {
        method: "POST", 
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({old_username: editing_u, username: u, password: p})
    });
    var data = await res.json();
    if(data.success) { closeModal(); loadUsers(); } else alert(data.msg);
}

async function deleteUser(u) {
    if(confirm("Excluir " + u + "?")) {
        await fetch("/admin/delete_user", {
            method: "POST", 
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({username: u})
        });
        loadUsers();
    }
}

// Reveal the login screen on load
document.getElementById("admin-login").style.display = "flex";

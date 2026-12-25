// Offline use and installation on the device.
(async () => {
    if (!("serviceWorker" in navigator)) return;
    const banner = byId("install"), closed = "pypam2_install_closed";
    const installed = matchMedia("(display-mode: standalone)").matches || navigator.standalone;

    function show(text, button, action) {
        const message = document.createElement("span"), close = document.createElement("button");
        message.textContent = text;
        close.textContent = "✕";
        close.className = "header-btn";
        close.setAttribute("aria-label", "Fechar o aviso");
        close.onclick = () => { banner.hidden = true; localStorage.setItem(closed, "1"); };
        banner.replaceChildren(message);
        if (button) {
            const act = document.createElement("button");
            act.textContent = button;
            act.className = "btn btn-primary";
            act.onclick = action;
            banner.append(act);
        }
        banner.append(close);
        banner.hidden = false;
    }

    if (!installed && !localStorage.getItem(closed)) {
        // iPhones keep separate files for the app and for Safari, so it is better to install first.
        const iphone = /iPhone|iPad|iPod/.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
        if (iphone) show("Antes de começar, instale o PyPAM: toque em Compartilhar e depois em “Adicionar à Tela de Início”.");
        addEventListener("beforeinstallprompt", (event) => {
            event.preventDefault();
            show("Instale o PyPAM para abrir pelo ícone, também sem internet.", "Instalar", async () => { banner.hidden = true; await event.prompt(); });
        });
    }

    const first = !navigator.serviceWorker.controller;
    const registration = await navigator.serviceWorker.register("sw.js", {updateViaCache: "none"});
    // A new version that was downloaded before enters now, while no program is running.
    if (registration.waiting && !first && !lastRun) {
        navigator.serviceWorker.addEventListener("controllerchange", () => { if (!lastRun) location.reload(); }, {once: true});
        registration.waiting.postMessage("update");
    }
    await navigator.serviceWorker.ready;
    document.documentElement.dataset.offline = "ready";
})().catch((error) => console.error("offline", error));

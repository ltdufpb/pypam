// The step-by-step view of the last execution. The server runs the program again, with the same
// lines typed, files and random numbers, and records each step for the visualizer.
let replaying = null;

function notice(text) {
    const made = document.createElement("p");
    made.className = "notice";
    made.textContent = text;
    return made;
}

async function openReplay() {
    const host = byId("replay-host"), run = lastRun;
    host.replaceChildren(notice("Gravando o passo a passo…"));
    host.scrollTop = 0;
    showView("replay-view");
    const request = replaying = new AbortController();
    try {
        const {name, code, files, inputs, seed} = run;
        const response = await fetch("/replay", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({name, code, files, inputs, seed}),
            signal: request.signal,
        });
        if (response.status === 403) return showLogin();
        const recording = await response.json();
        if (!response.ok) return host.replaceChildren(notice(recording.msg));
        for (const picture of recording.pictures || []) picture.src = `data:${imageType(`.${picture.type}`)};base64,${picture.data}`;
        host.replaceChildren();
        if (!run.output.startsWith(recording.output.trimEnd()) && run.output.length < TERMINAL_SHOWN) {
            host.append(notice("Esta gravação é uma nova execução, e a saída foi diferente da anterior. " +
                "Isso acontece, por exemplo, com data, hora e alguns números sorteados."));
        }
        ProgramVisualizer.show(host, recording);
    } catch (error) {
        if (error.name === "AbortError") return;
        console.error(error);
        host.replaceChildren(notice("Não foi possível mostrar o passo a passo. Tente de novo."));
    }
}

function closeReplay() {
    replaying?.abort();
    byId("replay-host").replaceChildren();
    showView("terminal-view");
}

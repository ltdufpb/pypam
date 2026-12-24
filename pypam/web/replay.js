// The step-by-step view of the last execution. The server runs the program again, with the same
// lines typed, files and random numbers, and records each step for the visualizer.
//
// The recording is kept, with the step the student is at, until discardReplay().
let replay = null;      // {request, run, recording, drawn}

function notice(text) {
    const made = document.createElement("p");
    made.className = "notice";
    made.textContent = text;
    return made;
}

function openReplay() {
    showView("replay-view");
    if (!replay) recordReplay(lastRun);
    else if (replay.recording && !replay.drawn) drawReplay();
}

function closeReplay() { showView("terminal-view"); }

function discardReplay() {
    replay?.request.abort();
    replay = null;
    byId("replay-host").replaceChildren();
}

async function recordReplay(run) {
    const made = replay = {request: new AbortController(), run, recording: null, drawn: false};
    byId("replay-host").replaceChildren(notice("Gravando o passo a passo…"));
    let problem = "Não foi possível mostrar o passo a passo. Tente de novo.";
    try {
        const {name, code, files, inputs, seed} = run;
        const response = await fetch("/replay", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({name, code, files, inputs, seed}),
            signal: made.request.signal,
        });
        if (made !== replay) return;        // discarded while it was being recorded
        if (response.status === 403) return showLogin();
        const answer = await response.json();
        if (made !== replay) return;
        if (response.ok) {
            made.recording = answer;
            // The visualizer needs the size of the screen: a hidden view is drawn when it opens
            if (byId("replay-view").style.display !== "none") drawReplay();
            return;
        }
        problem = answer.msg || problem;
    } catch (error) {
        if (made !== replay) return;
        console.error(error);
    }
    replay = null;      // the button tries again
    byId("replay-host").replaceChildren(notice(problem));
}

function drawReplay() {
    const host = byId("replay-host"), {run, recording} = replay;
    replay.drawn = true;
    for (const picture of recording.pictures || []) picture.src = `data:${imageType(`.${picture.type}`)};base64,${picture.data}`;
    host.replaceChildren();
    host.scrollTop = 0;
    if (!run.output.startsWith(recording.output.trimEnd()) && run.output.length < TERMINAL_SHOWN) {
        host.append(notice("Esta gravação é uma nova execução, e a saída foi diferente da anterior. " +
            "Isso acontece, por exemplo, com data, hora e alguns números sorteados."));
    }
    ProgramVisualizer.show(host, recording);
}

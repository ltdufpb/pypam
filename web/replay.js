// The step-by-step view of the last execution. The program runs again, with the same lines typed,
// files and random numbers, and each step is recorded for the visualizer.
//
// The recording is kept, with the step the student is at, until discardReplay().
const REPLAY_LIMIT = 90000;     // milliseconds
let replay = null;      // {request, run, recording, drawn, limit}

function notice(text) {
    const made = document.createElement("p");
    made.className = "notice";
    made.textContent = text;
    return made;
}

function openReplay() {
    showView("replay-view");
    if (!replay?.recording && !replay?.request) recordReplay(lastRun);
    else if (replay.recording && !replay.drawn) drawReplay();
}

function closeReplay() { showView("terminal-view"); }

function discardReplay() {
    clearTimeout(replay?.limit);
    if (replay?.request) engine.stop(replay.request);
    replay = null;
    byId("replay-host").replaceChildren();
}

function recordReplay(run) {
    const made = replay = {request: null, run, recording: null, drawn: false};
    const fail = (text) => {
        if (made !== replay) return;
        discardReplay();        // the button tries again
        byId("replay-host").replaceChildren(notice(text));
    };
    byId("replay-host").replaceChildren(notice("Gravando o passo a passo…"));
    const {name, files, inputs, seed} = run;
    let output = "";
    made.request = engine.run({replay: true, name, files, inputs, seed}, {
        output: (text) => { output += text; },
        message: (message) => {
            if (made !== replay) return;        // discarded while it was being recorded
            if (message.type === "recording") {
                made.recording = JSON.parse(new TextDecoder().decode(message.data));
                // The visualizer needs the size of the screen: a hidden view is drawn when it opens
                if (byId("replay-view").style.display !== "none") drawReplay();
            } else if (["end", "failure"].includes(message.type)) {
                clearTimeout(made.limit);
                made.request = null;
                if (output || message.text) console.error(output || message.text);
                if (!made.recording) fail("Não foi possível mostrar o passo a passo deste programa.");
            }
        },
    });
    made.limit = setTimeout(() => fail("O programa demora demais para o passo a passo. Tente com menos repetições."), REPLAY_LIMIT);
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

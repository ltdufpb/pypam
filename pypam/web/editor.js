// Python built-ins coloured like keywords, as in the previous editor
const BUILTINS = new Set(("abs all any ascii bin bool breakpoint bytearray bytes callable chr classmethod compile " +
    "complex delattr dict dir divmod enumerate eval exec filter float format frozenset getattr globals " +
    "hasattr hash help hex id input int isinstance issubclass iter len list locals map max memoryview min " +
    "next object oct open ord pow print property range repr reversed round set setattr slice sorted " +
    "staticmethod str sum super tuple type vars zip").split(" "));
const builtinMark = CM.Decoration.mark({class: "cm-builtin"});

function builtinDecorations(view) {
    const builder = new CM.RangeSetBuilder();
    for (const {from, to} of view.visibleRanges) {
        CM.syntaxTree(view.state).iterate({from, to, enter: (node) => {
            if (node.name === "VariableName" && BUILTINS.has(view.state.doc.sliceString(node.from, node.to))) {
                builder.add(node.from, node.to, builtinMark);
            }
        }});
    }
    return builder.finish();
}

const builtins = CM.ViewPlugin.fromClass(class {
    constructor(view) { this.decorations = builtinDecorations(view); }
    update(update) {
        if (update.docChanged || update.viewportChanged || CM.syntaxTree(update.state) !== CM.syntaxTree(update.startState)) {
            this.decorations = builtinDecorations(update.view);
        }
    }
}, {decorations: (plugin) => plugin.decorations});

// Python colours (VS Code Light)
const highlight = CM.HighlightStyle.define([
    {tag: CM.tags.keyword, color: "#0000ff", fontWeight: "bold"},
    {tag: [CM.tags.bool, CM.tags.null, CM.tags.self], color: "#0000ff"},
    {tag: CM.tags.string, color: "#a31515"},
    {tag: CM.tags.comment, color: "#008000", fontStyle: "italic"},
    {tag: CM.tags.number, color: "#098658"},
    {tag: [CM.tags.function(CM.tags.definition(CM.tags.variableName)), CM.tags.definition(CM.tags.className)], color: "#795e26"},
    {tag: CM.tags.operator, color: "#333"}
]);

const theme = CM.EditorView.theme({
    "&": {height: "100%", fontSize: "14px", backgroundColor: "#fff"},
    "&.cm-focused": {outline: "none"},
    ".cm-scroller": {fontFamily: '"Fira Code", monospace', lineHeight: "1.6"},
    ".cm-gutters": {backgroundColor: "#f8f9fa", borderRight: "1px solid #e5e7eb", color: "#adb5bd"},
    ".cm-lineNumbers .cm-gutterElement": {padding: "0 8px"},
    ".cm-builtin": {color: "#0000ff"}
});

// Tab inserts four spaces at the cursor
function insertTab(view) {
    view.dispatch(view.state.replaceSelection("    "), {scrollIntoView: true, userEvent: "input"});
    return true;
}

const extensions = [
    CM.lineNumbers(),
    CM.history(),
    CM.drawSelection(),
    CM.indentOnInput(),
    CM.bracketMatching(),
    CM.python(),
    CM.indentUnit.of("    "),
    CM.EditorState.tabSize.of(4),
    // Backspace deletes one character, also inside indentation
    CM.keymap.of([{key: "Tab", run: insertTab}, {key: "Backspace", run: CM.deleteCharBackwardStrict}, ...CM.defaultKeymap, ...CM.historyKeymap]),
    CM.syntaxHighlighting(highlight),
    builtins,
    theme,
    CM.EditorView.contentAttributes.of({autocapitalize: "off", autocorrect: "off", spellcheck: "false"}),
    CM.EditorView.updateListener.of((update) => { if (update.docChanged) scheduleSave(); }),
];

const editor = new CM.EditorView({parent: byId("editor-container"), extensions});

// Shows another file, whose history of changes starts empty
function setEditorText(text) {
    editor.setState(CM.EditorState.create({doc: text, extensions}));
}

function clearEditor() {
    if (confirm("Deseja realmente limpar todo o código?")) {
        editor.dispatch({changes: {from: 0, to: editor.state.doc.length, insert: ""}});
    }
}

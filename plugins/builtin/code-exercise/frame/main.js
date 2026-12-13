import { EditorView, basicSetup, python } from "./vendor/codemirror.bundle.js";
import { activity, onGetState, onInit, onRunResult, onShowFeedback, ready, requestRun, resize, submit } from "./frame-client.js";

const CONTRACT = "item-type@1";
const EDITOR_LABEL = "Code editor";
const PASSED_TEXT = "passed";
const HIDDEN_COUNT_LINE = /^Hidden tests: \d+ of \d+ passed\.$/m;
const EMPTY_RESULT = { tests: [], stdout: "", stderr: "", timed_out: false, memory_exceeded: false };
const elements = Object.fromEntries(
  ["prompt", "editor", "run", "submit", "run-done", "run-timeout", "results", "output", "result", "feedback", "hidden-count"].map((id) => [id, document.getElementById(id)]),
);

let editor = null;
let entry = "";
let otherFiles = {};
let lastResult = EMPTY_RESULT;
let finished = false;

function currentFiles() {
  return { ...otherFiles, [entry]: editor ? editor.state.doc.toString() : "" };
}

function setBusy(busy) {
  const locked = busy || finished;
  elements.run.disabled = locked;
  elements.submit.disabled = locked;
  elements.run.textContent = busy ? "Running" : "Run";
}

function createEditor(text) {
  editor?.destroy();
  elements.editor.replaceChildren();
  editor = new EditorView({
    doc: text,
    parent: elements.editor,
    extensions: [
      basicSetup,
      python(),
      EditorView.lineWrapping,
      EditorView.contentAttributes.of({ "aria-label": EDITOR_LABEL }),
      EditorView.updateListener.of((update) => {
        if (update.docChanged) {
          activity("input");
        }
      }),
    ],
  });
}

function resultRow(test) {
  const row = document.createElement("li");
  row.dataset.testid = "test-result";
  row.dataset.name = test.name;
  row.dataset.passed = String(test.passed === true);
  const title = document.createElement("strong");
  title.textContent = `${test.name}: ${test.passed ? PASSED_TEXT : "failed"}`;
  row.append(title);
  if (test.message) {
    const message = document.createElement("span");
    message.className = "message";
    message.textContent = test.message;
    row.append(message);
  }
  return row;
}

function showOutput(result) {
  const text = [result.stdout, result.stderr].filter((part) => part).join("\n");
  elements.output.textContent = text;
  elements.output.hidden = text === "";
}

function showRunResult(result) {
  lastResult = { ...EMPTY_RESULT, ...result };
  elements.results.replaceChildren(...lastResult.tests.map(resultRow));
  elements["run-timeout"].hidden = !lastResult.timed_out;
  const passed = lastResult.tests.filter((test) => test.passed).length;
  elements["run-done"].textContent = `Run finished: ${passed} of ${lastResult.tests.length} visible tests passed.`;
  elements["run-done"].hidden = false;
  showOutput(lastResult);
  setBusy(false);
  resize();
}

function startRun() {
  elements["run-done"].hidden = true;
  elements["run-timeout"].hidden = true;
  setBusy(true);
  requestRun(currentFiles(), entry);
}

function startSubmit() {
  elements["run-done"].hidden = true;
  setBusy(true);
  submit({ files: currentFiles(), entry });
}

function showFeedback(message) {
  finished = true;
  setBusy(false);
  elements.feedback.textContent = message.feedback ?? "";
  const hiddenLine = HIDDEN_COUNT_LINE.exec(message.feedback ?? "");
  elements["hidden-count"].textContent = hiddenLine ? hiddenLine[0] : "";
  elements["hidden-count"].hidden = !hiddenLine;
  elements.result.hidden = false;
  editor?.contentDOM.setAttribute("contenteditable", "false");
  resize();
}

onInit((message) => {
  const body = message.body ?? {};
  entry = body.entry ?? "";
  const files = body.starter_files ?? {};
  otherFiles = Object.fromEntries(Object.entries(files).filter(([name]) => name !== entry));
  if (typeof body.prompt_html === "string") {
    elements.prompt.innerHTML = body.prompt_html;
  } else {
    elements.prompt.textContent = body.prompt ?? "";
  }
  createEditor(files[entry] ?? "");
  resize();
});
onGetState(() => ({ files: currentFiles(), result: lastResult }));
onRunResult(showRunResult);
onShowFeedback(showFeedback);
elements.run.addEventListener("click", startRun);
elements.submit.addEventListener("click", startSubmit);

ready(CONTRACT);

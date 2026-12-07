import { activity, onGetState, onInit, ready, resize } from "./frame-client.js";

const CONTRACT = "tool@1";
const countElement = document.getElementById("count");
let state = { count: 0 };

function show(nextState) {
  state = { ...nextState };
  countElement.textContent = String(state.count);
}

function change(step) {
  show({ ...state, count: state.count + step });
  activity(step > 0 ? "plus" : "minus");
}

onInit((message) => {
  show(message.state ?? { count: 0 });
  resize();
});
onGetState(() => ({ ...state }));

document.getElementById("plus").addEventListener("click", () => change(1));
document.getElementById("minus").addEventListener("click", () => change(-1));

ready(CONTRACT);

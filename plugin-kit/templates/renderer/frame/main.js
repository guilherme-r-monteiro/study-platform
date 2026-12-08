import { error, onGetState, onInit, ready, resize } from "./frame-client.js";

const CONTRACT = "renderer@1";
const LANGUAGE = "upper";
const blockElement = document.getElementById("block");

function render(block) {
  if (block?.language !== LANGUAGE) {
    error("unsupported_language", `This renderer takes only the language ${LANGUAGE}.`);
    return;
  }
  blockElement.textContent = block.source.toUpperCase();
  resize();
}

onInit((message) => render(message.block));
onGetState(() => ({}));

ready(CONTRACT);

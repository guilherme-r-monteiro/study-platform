import { button, element, tagged } from "../lib/dom.js";

const CANVAS_WIDTH = 600;
const CANVAS_HEIGHT = 400;
const PEN_WIDTH = 4;
const ERASER_WIDTH = 24;
const PEN_COLOR = "#111111";
const PAPER_COLOR = "#ffffff";
const IMAGE_TYPE = "image/png";
const CANVAS_LABEL = "Drawing area";
const DRAWING_NAME = "drawing.png";

function pointOf(canvas, event) {
  const box = canvas.getBoundingClientRect();
  return { x: ((event.clientX - box.left) * CANVAS_WIDTH) / box.width, y: ((event.clientY - box.top) * CANVAS_HEIGHT) / box.height };
}

function paper(canvas) {
  const context = canvas.getContext("2d");
  context.fillStyle = PAPER_COLOR;
  context.fillRect(0, 0, CANVAS_WIDTH, CANVAS_HEIGHT);
  context.lineCap = "round";
  context.lineJoin = "round";
  return context;
}

function toFile(canvas) {
  return new Promise((resolve) => canvas.toBlob((blob) => resolve(new File([blob], DRAWING_NAME, { type: IMAGE_TYPE })), IMAGE_TYPE));
}

export function createDrawing({ onUse }) {
  const canvas = tagged(element("canvas", "drawing-canvas"), "file-drawing");
  canvas.width = CANVAS_WIDTH;
  canvas.height = CANVAS_HEIGHT;
  canvas.setAttribute("role", "img");
  canvas.setAttribute("aria-label", CANVAS_LABEL);
  const context = paper(canvas);
  let erasing = false;
  let last = null;
  let touched = false;

  const stroke = (from, to) => {
    context.strokeStyle = erasing ? PAPER_COLOR : PEN_COLOR;
    context.lineWidth = erasing ? ERASER_WIDTH : PEN_WIDTH;
    context.beginPath();
    context.moveTo(from.x, from.y);
    context.lineTo(to.x, to.y);
    context.stroke();
  };
  const move = (event) => {
    if (last) {
      const next = pointOf(canvas, event);
      stroke(last, next);
      last = next;
      touched = true;
      use.disabled = false;
    }
  };
  const stop = () => {
    last = null;
  };
  canvas.addEventListener("pointerdown", (event) => {
    canvas.setPointerCapture(event.pointerId);
    last = pointOf(canvas, event);
    stroke(last, last);
    touched = true;
    use.disabled = false;
  });
  canvas.addEventListener("pointermove", move);
  canvas.addEventListener("pointerup", stop);
  canvas.addEventListener("pointercancel", stop);

  const mode = (label, testid, eraser) => {
    const node = button(label, "btn", testid, () => {
      erasing = eraser;
      pen.setAttribute("aria-pressed", String(!eraser));
      eraserButton.setAttribute("aria-pressed", String(eraser));
    });
    return node;
  };
  const pen = mode("Pen", "drawing-pen", false);
  const eraserButton = mode("Eraser", "drawing-eraser", true);
  pen.setAttribute("aria-pressed", "true");
  eraserButton.setAttribute("aria-pressed", "false");
  const clear = button("Clear", "btn", "drawing-clear", () => {
    paper(canvas);
    touched = false;
    use.disabled = true;
  });
  const use = button("Use drawing", "btn btn-primary", "drawing-use", async () => {
    if (touched) {
      onUse(await toFile(canvas));
    }
  });
  use.disabled = true;
  return element("div", "stack-sm drawing", canvas, element("div", "row", pen, eraserButton, clear, use));
}

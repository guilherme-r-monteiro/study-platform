import { readCall } from "../api.js";
import { button, element, notice, tagged } from "../lib/dom.js";
import { fileMediaNode } from "../lib/file-media.js";
import { createRecorder } from "../recorder.js";
import { createDrawing } from "./drawing.js";
import { midiSupported, startMidiRecording } from "./midi-recorder.js";

const UPLOAD_ROUTE = "/api/v1/upload_input_file";
const KIB = 1024;
const MIB = KIB * KIB;
const UPLOAD_FAILED = "The file was not uploaded. Try again.";
const UNSUPPORTED = "This file type is not accepted.";
const TOO_LARGE = "The file is larger than 200 MB.";
const AUDIO_NAME = "recording";
const VIDEO_NAME = "video";
const REFUSALS = { unsupported_media_type: UNSUPPORTED, file_too_large: TOO_LARGE };
const KIND_ORDER = ["photo", "drawing", "file", "video", "audio", "midi"];

function sizeText(bytes) {
  return bytes >= MIB ? `${(bytes / MIB).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / KIB))} KB`;
}

function pickerInput(testid, attributes) {
  const input = tagged(element("input", "file-picker"), testid);
  input.type = "file";
  Object.entries(attributes).forEach(([name, value]) => input.setAttribute(name, value));
  return input;
}

function labelled(text, ...controls) {
  return element("div", "stack-sm file-control", element("span", "label", text), ...controls);
}

function reasonOf(error) {
  return REFUSALS[error?.errors?.[0]?.code] ?? UPLOAD_FAILED;
}

export function mountFileControls(container, { accepts, subjectId, itemId, onReady }) {
  let uploaded = [];
  const list = tagged(element("ul", "list uploaded-list"), "uploaded-list");
  const message = element("div", "");
  const controls = [];

  const renderList = () => {
    list.replaceChildren(
      ...uploaded.map((file) =>
        tagged(element("li", "uploaded-file", fileMediaNode(file), element("span", "list-main", `${file.name} (${sizeText(file.bytes)})`)), "uploaded-file"),
      ),
    );
  };

  const upload = async (blob, name) => {
    message.replaceChildren();
    const form = new FormData();
    form.append("subject_id", subjectId);
    form.append("item_id", itemId);
    form.append("file", blob, name);
    try {
      const stored = await readCall(fetch(UPLOAD_ROUTE, { method: "POST", body: form }));
      uploaded = [...uploaded, { ...stored, name }];
      renderList();
      onReady(uploaded);
    } catch (error) {
      message.replaceChildren(notice(reasonOf(error)));
    }
  };

  const pickFrom = (input) => {
    input.addEventListener("change", async () => {
      const [file] = input.files;
      if (file) {
        await upload(file, file.name);
        input.value = "";
      }
    });
    controls.push(input);
    return input;
  };

  const recorderControl = (kind, name, startId, stopId, startLabel) => {
    const state = element("p", "muted small", "");
    state.setAttribute("role", "status");
    const recorder = createRecorder({ kind, onDenied: (text) => message.replaceChildren(notice(text)) });
    const start = button(startLabel, "btn", startId, async () => {
      if (await recorder.start()) {
        start.disabled = true;
        stop.disabled = false;
        state.textContent = "Recording";
      }
    });
    const stop = button("Stop", "btn", stopId, async () => {
      stop.disabled = true;
      const blob = await recorder.stop();
      start.disabled = false;
      state.textContent = "";
      await upload(blob, `${name}.${blob.type.includes("mp4") ? "mp4" : "webm"}`);
    });
    stop.disabled = true;
    controls.push(start, stop);
    return element("div", "row", start, stop, state);
  };

  const midiRecorder = () => {
    let session = null;
    const start = button("Record MIDI", "btn", "midi-record-start", async () => {
      session = await startMidiRecording();
      start.disabled = true;
      stop.disabled = false;
    });
    const stop = button("Stop", "btn", "midi-record-stop", async () => {
      stop.disabled = true;
      const file = session.stop();
      start.disabled = false;
      await upload(file, file.name);
    });
    stop.disabled = true;
    controls.push(start, stop);
    return element("div", "row", start, stop);
  };

  const builders = {
    photo: () => labelled("Photo", pickFrom(pickerInput("file-photo", { accept: "image/*", capture: "environment", "aria-label": "Take or choose a photo" }))),
    drawing: () => {
      const drawing = createDrawing({ onUse: (file) => upload(file, file.name) });
      controls.push(...drawing.querySelectorAll("button"));
      return labelled("Drawing", drawing);
    },
    file: () => labelled("File", pickFrom(pickerInput("file-any", { "aria-label": "Choose a file" }))),
    video: () =>
      labelled(
        "Video",
        recorderControl("video", VIDEO_NAME, "video-record-start", "video-record-stop", "Record video"),
        pickFrom(pickerInput("file-video", { accept: "video/*", capture: "", "aria-label": "Choose or record a video file" })),
      ),
    audio: () =>
      labelled(
        "Audio",
        recorderControl("audio", AUDIO_NAME, "record-start", "record-stop", "Record"),
        pickFrom(pickerInput("file-audio", { accept: "audio/*", "aria-label": "Choose an audio file" })),
      ),
    midi: () =>
      labelled(
        "MIDI",
        ...(midiSupported() ? [midiRecorder()] : []),
        pickFrom(pickerInput("file-midi", { accept: ".mid,.midi,audio/midi", "aria-label": "Choose a MIDI file" })),
      ),
  };

  const kinds = KIND_ORDER.filter((kind) => accepts.includes(kind));
  const root = tagged(element("section", "card card-body stack file-controls", ...kinds.map((kind) => builders[kind]()), list, message), "file-controls");
  container.append(root);
  return {
    element: root,
    files: () => uploaded,
    lock() {
      controls.forEach((control) => {
        control.disabled = true;
      });
    },
  };
}

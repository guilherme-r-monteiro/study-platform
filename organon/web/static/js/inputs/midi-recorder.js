const TICKS_PER_QUARTER = 480;
const TICKS_PER_SECOND = 960;
const MS_PER_SECOND = 1000;
const NOTE_STATUS_MASK = 0xf0;
const NOTE_ON = 0x90;
const NOTE_OFF = 0x80;
const MIDI_MIME = "audio/midi";
const MIDI_NAME = "recording.mid";
const END_OF_TRACK = [0x00, 0xff, 0x2f, 0x00];
const VLQ_MORE = 0x80;
const VLQ_MASK = 0x7f;
const VLQ_SHIFT = 7;
const UINT32_BYTES = 4;
const BYTE_MASK = 0xff;
const BYTE_BITS = 8;

function variableLength(value) {
  const bytes = [value & VLQ_MASK];
  let rest = value >>> VLQ_SHIFT;
  while (rest > 0) {
    bytes.unshift((rest & VLQ_MASK) | VLQ_MORE);
    rest >>>= VLQ_SHIFT;
  }
  return bytes;
}

function uint(value, size) {
  return Array.from({ length: size }, (_, index) => (value >>> (BYTE_BITS * (size - 1 - index))) & BYTE_MASK);
}

function trackBytes(events) {
  let previous = 0;
  const body = events.flatMap(({ at, data }) => {
    const ticks = Math.round((at * TICKS_PER_SECOND) / MS_PER_SECOND);
    const delta = variableLength(Math.max(0, ticks - previous));
    previous = Math.max(previous, ticks);
    return [...delta, ...data];
  });
  return [...body, ...END_OF_TRACK];
}

export function midiFileBytes(events) {
  const header = [..."MThd"].map((char) => char.charCodeAt(0)).concat(uint(6, UINT32_BYTES), uint(0, 2), uint(1, 2), uint(TICKS_PER_QUARTER, 2));
  const track = trackBytes(events);
  const trackHeader = [..."MTrk"].map((char) => char.charCodeAt(0)).concat(uint(track.length, UINT32_BYTES));
  return new Uint8Array([...header, ...trackHeader, ...track]);
}

export function midiSupported() {
  return typeof navigator.requestMIDIAccess === "function";
}

export async function startMidiRecording() {
  const access = await navigator.requestMIDIAccess();
  const started = performance.now();
  const events = [];
  const inputs = [...access.inputs.values()];
  const listener = (message) => {
    const [status, first, second] = message.data;
    const kind = status & NOTE_STATUS_MASK;
    if (kind === NOTE_ON || kind === NOTE_OFF) {
      events.push({ at: performance.now() - started, data: [status, first, second ?? 0] });
    }
  };
  inputs.forEach((input) => input.addEventListener("midimessage", listener));
  return {
    stop() {
      inputs.forEach((input) => input.removeEventListener("midimessage", listener));
      return new File([midiFileBytes(events)], MIDI_NAME, { type: MIDI_MIME });
    },
  };
}

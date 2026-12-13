const TYPES = ["audio/webm;codecs=opus", "audio/mp4", "audio/ogg"];
const DENIED_TEXT = "Microphone not allowed";

function supportedType() {
  return TYPES.find((type) => MediaRecorder.isTypeSupported(type));
}

export function createRecorder({ onStop, onDenied }) {
  let state = "idle";
  let media = null;
  let stream = null;
  let chunks = [];

  async function openStream() {
    try {
      return await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
      onDenied?.(DENIED_TEXT);
      return null;
    }
  }

  return {
    get state() {
      return state;
    },
    async start() {
      stream = await openStream();
      if (!stream) {
        return false;
      }
      const type = supportedType();
      media = new MediaRecorder(stream, type ? { mimeType: type } : undefined);
      chunks = [];
      media.addEventListener("dataavailable", (event) => chunks.push(event.data));
      media.start();
      state = "recording";
      return true;
    },
    stop() {
      return new Promise((resolve) => {
        media.addEventListener(
          "stop",
          () => {
            stream.getTracks().forEach((track) => track.stop());
            state = "idle";
            const blob = new Blob(chunks, { type: media.mimeType });
            onStop?.(blob);
            resolve(blob);
          },
          { once: true },
        );
        media.stop();
      });
    },
  };
}

const TYPES = {
  audio: ["audio/webm;codecs=opus", "audio/mp4", "audio/ogg"],
  video: ["video/webm;codecs=vp9,opus", "video/webm", "video/mp4"],
};
const DENIED_TEXT = { audio: "Microphone not allowed", video: "Camera or microphone not allowed" };

function supportedType(kind) {
  return TYPES[kind].find((type) => MediaRecorder.isTypeSupported(type));
}

export function createRecorder({ onStop, onDenied, kind = "audio" }) {
  let state = "idle";
  let media = null;
  let stream = null;
  let chunks = [];

  async function openStream() {
    try {
      return await navigator.mediaDevices.getUserMedia({ audio: true, video: kind === "video" });
    } catch {
      onDenied?.(DENIED_TEXT[kind]);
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
      const type = supportedType(kind);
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

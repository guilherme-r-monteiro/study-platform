import { element } from "./dom.js";

const IMAGE_ALT = "Uploaded image";
const OPEN_LABEL = "Open file";
const MEDIA_TAGS = { image: "img", audio: "audio", video: "video" };
const CONTROLLED = new Set(["audio", "video"]);

export function kindOf(mediaType) {
  return String(mediaType ?? "").split("/")[0];
}

export function mediaNode({ kind, url, label }) {
  const tag = MEDIA_TAGS[kind];
  if (!tag) {
    const link = element("a", "btn", label ?? OPEN_LABEL);
    link.href = url;
    link.target = "_blank";
    link.rel = "noopener";
    return link;
  }
  const node = element(tag, `file-media file-media-${kind}`);
  node.src = url;
  if (kind === "image") {
    node.alt = label ?? IMAGE_ALT;
  }
  if (CONTROLLED.has(kind)) {
    node.controls = true;
    node.preload = "metadata";
    node.setAttribute("aria-label", label ?? kind);
  }
  if (kind === "video") {
    node.playsInline = true;
  }
  return node;
}

export function fileMediaNode(file) {
  return mediaNode({ kind: kindOf(file.media_type), url: file.url, label: file.name });
}

export function referenceMediaNode(media) {
  return mediaNode({ kind: media.kind, url: media.url });
}

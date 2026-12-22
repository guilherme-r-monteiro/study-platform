const MODEL_VIEWER_SRC = "/vendor/model-viewer/model-viewer.min.js";
const MODEL_ELEMENT = "model-viewer";
const PERCENT = 100;
const REPLAY_LABEL = "Replay";
const ZOOM_LABEL = "Zoom";
const FULL_LABEL = "Show all";
const MODEL_ALT_FALLBACK = "3D model";
const END_TOLERANCE_S = 0.02;
const MS_PER_SECOND = 1000;

let modelViewerLoading = null;

function element(tag, className, ...children) {
  const node = document.createElement(tag);
  node.className = className;
  node.append(...children);
  return node;
}

function figure(kind, index, ...children) {
  const node = element("figure", `media-item media-${kind.replace("_", "-")}`, ...children);
  node.dataset.testid = `media-${kind}-${index}`;
  return node;
}

function button(label, testid, onClick) {
  const node = element("button", "btn media-button", label);
  node.type = "button";
  node.dataset.testid = testid;
  node.addEventListener("click", onClick);
  return node;
}

function imageElement(entry) {
  const image = element("img", "media-image");
  image.alt = entry.alt ?? "";
  image.src = entry.url;
  image.decoding = "async";
  return image;
}

function zoomGeometry([x0, y0, x1, y1]) {
  return {
    "--zoom-scale": `${PERCENT / (x1 - x0)}%`,
    "--zoom-x": `${-x0 * PERCENT}%`,
    "--zoom-y": `${-y0 * PERCENT}%`,
  };
}

function setZoomRatio(stage, image, [x0, y0, x1, y1]) {
  const apply = () => {
    if (image.naturalWidth > 0 && image.naturalHeight > 0) {
      stage.style.setProperty("--zoom-ratio", String(((x1 - x0) * image.naturalWidth) / ((y1 - y0) * image.naturalHeight)));
    }
  };
  if (image.complete) {
    apply();
  } else {
    image.addEventListener("load", apply, { once: true });
  }
}

function outline([x0, y0, x1, y1]) {
  const node = element("span", "media-outline");
  Object.assign(node.style, {
    left: `${x0 * PERCENT}%`,
    top: `${y0 * PERCENT}%`,
    width: `${(x1 - x0) * PERCENT}%`,
    height: `${(y1 - y0) * PERCENT}%`,
  });
  node.setAttribute("aria-hidden", "true");
  return node;
}

function renderImage(entry, index) {
  return figure("image", index, imageElement(entry));
}

function renderImageRegion(entry, index) {
  const image = imageElement(entry);
  const stage = element("div", "media-stage", image, outline(entry.region));
  Object.entries(zoomGeometry(entry.region)).forEach(([name, value]) => stage.style.setProperty(name, value));
  setZoomRatio(stage, image, entry.region);
  const node = figure("image_region", index, stage);
  const toggle = button(ZOOM_LABEL, `media-zoom-${index}`, () => {
    const zoomed = node.classList.toggle("is-zoomed");
    toggle.textContent = zoomed ? FULL_LABEL : ZOOM_LABEL;
    toggle.setAttribute("aria-pressed", String(zoomed));
  });
  toggle.setAttribute("aria-pressed", "false");
  node.append(element("div", "media-actions", toggle));
  return node;
}

function stopAtEnd(player, entry) {
  let timer = null;
  const clear = () => {
    clearTimeout(timer);
    timer = null;
  };
  const finish = () => {
    clear();
    player.pause();
    player.currentTime = entry.end_s;
  };
  const arm = () => {
    clear();
    const remaining = Math.max(0, entry.end_s - player.currentTime) / (player.playbackRate || 1);
    timer = setTimeout(finish, remaining * MS_PER_SECOND);
  };
  player.addEventListener("play", () => {
    if (player.currentTime < entry.start_s || player.currentTime >= entry.end_s - END_TOLERANCE_S) {
      player.currentTime = entry.start_s;
    }
    arm();
  });
  player.addEventListener("seeked", () => (player.paused ? undefined : arm()));
  player.addEventListener("pause", () => {
    clear();
    if (player.currentTime > entry.end_s) {
      player.currentTime = entry.end_s;
    }
  });
  player.addEventListener("timeupdate", () => {
    if (player.currentTime >= entry.end_s - END_TOLERANCE_S && !player.paused) {
      finish();
    }
  });
  player.addEventListener("loadedmetadata", () => {
    if (player.currentTime < entry.start_s) {
      player.currentTime = entry.start_s;
    }
  });
}

function renderRange(tag, kind, entry, index) {
  const player = element(tag, `media-player media-${tag}`);
  player.controls = true;
  player.preload = "metadata";
  player.src = entry.url;
  if (tag === "video") {
    player.playsInline = true;
  }
  stopAtEnd(player, entry);
  const replay = button(REPLAY_LABEL, `media-replay-${index}`, () => {
    player.currentTime = entry.start_s;
    player.play().catch(() => undefined);
  });
  return figure(kind, index, player, element("div", "media-actions", replay));
}

function loadModelViewer() {
  modelViewerLoading ??= import(MODEL_VIEWER_SRC).catch((error) => {
    modelViewerLoading = null;
    throw error;
  });
  return modelViewerLoading;
}

function renderModel(entry, index) {
  const viewer = document.createElement(MODEL_ELEMENT);
  viewer.className = "media-model";
  viewer.setAttribute("src", entry.url);
  viewer.setAttribute("alt", entry.alt || MODEL_ALT_FALLBACK);
  viewer.setAttribute("camera-controls", "");
  viewer.setAttribute("touch-action", "pan-y");
  loadModelViewer().catch(() => viewer.replaceWith(element("p", "muted small", entry.alt || MODEL_ALT_FALLBACK)));
  return figure("model3d", index, viewer);
}

const RENDERERS = {
  image: renderImage,
  image_region: renderImageRegion,
  audio_range: (entry, index) => renderRange("audio", "audio_range", entry, index),
  video_range: (entry, index) => renderRange("video", "video_range", entry, index),
  model3d: renderModel,
};

export function renderMedia(container, media) {
  const nodes = (media ?? []).flatMap((entry, index) => {
    const render = RENDERERS[entry.kind];
    return render ? [render(entry, index)] : [];
  });
  container.replaceChildren(...nodes);
  return container;
}

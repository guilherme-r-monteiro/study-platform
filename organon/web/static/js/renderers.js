import { call } from "./api.js";

let loaded = new Map();

async function fetchRenderers(subjectId, pathId) {
  const { renderers } = await call("get_renderers", { subject_id: subjectId, path_id: pathId });
  return Object.fromEntries(
    renderers.flatMap(({ languages, view_url, plugin_id, version }) =>
      languages.map((language) => [language, { view_url, plugin_id, version }]),
    ),
  );
}

export function loadRenderers(subjectId, pathId) {
  const key = JSON.stringify([subjectId, pathId]);
  if (!loaded.has(key)) {
    const request = fetchRenderers(subjectId, pathId).catch((error) => {
      loaded = new Map([...loaded].filter(([name]) => name !== key));
      throw error;
    });
    loaded = new Map([...loaded, [key, request]]);
  }
  return loaded.get(key);
}

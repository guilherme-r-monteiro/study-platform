import { startHeartbeat } from "./heartbeat.js";
import { startNav } from "./nav.js";
import { startOfflineBanner } from "./offline.js";
import { renderEmptySection, start } from "./router.js";
import { activeContext } from "./state.js";

function lazySection(load, name, title) {
  return (main, params) => {
    if (Object.entries(params).some(([key, value]) => key !== "query" && value === "")) {
      renderEmptySection(main, name, title);
      return;
    }
    load().then((module) => module.render(main, params));
  };
}

const today = { render: lazySection(() => import("./sections/today.js"), "today", "Today") };
const read = { render: lazySection(() => import("./sections/read.js"), "read", "Read") };
const review = { render: lazySection(() => import("./sections/review.js"), "review", "Review cards") };
const item = { render: lazySection(() => import("./sections/item.js"), "item", "Item") };
const listen = { render: lazySection(() => import("./sections/listen.js"), "listen", "Listen") };
const watch = { render: lazySection(() => import("./sections/watch.js"), "watch", "Watch") };
const recall = { render: lazySection(() => import("./sections/recall.js"), "recall", "Recall") };
const write = { render: lazySection(() => import("./sections/write.js"), "write", "Write") };
const practice = { render: lazySection(() => import("./sections/practice.js"), "practice", "Practice") };
const progress = { render: lazySection(() => import("./sections/progress.js"), "progress", "Progress") };
const history = { render: lazySection(() => import("./sections/history.js"), "history", "History") };
const time = { render: lazySection(() => import("./sections/time.js"), "time", "Study time") };
const plan = { render: lazySection(() => import("./sections/plan.js"), "plan", "Plan") };
const corpus = { render: lazySection(() => import("./sections/corpus.js"), "corpus", "Corpus") };
const source = { render: lazySection(() => import("./sections/source.js"), "source", "Source") };
const paths = { render: lazySection(() => import("./sections/paths.js"), "paths", "Paths") };
const plugins = { render: lazySection(() => import("./sections/plugins.js"), "plugins", "Plugins") };

const ROUTES = [
  { pattern: "today", name: "today", render: today.render },
  { pattern: "read/:unit_id", name: "read", render: read.render },
  { pattern: "listen", name: "listen", render: listen.render },
  { pattern: "listen/:narration_id", name: "listen", render: listen.render },
  { pattern: "watch/:unit_id", name: "watch", render: watch.render },
  { pattern: "review", name: "review", render: review.render },
  { pattern: "recall", name: "recall", render: recall.render },
  { pattern: "recall/:unit_id", name: "recall", render: recall.render },
  { pattern: "write/:unit_id", name: "write", render: write.render },
  { pattern: "item/:item_id", name: "item", render: item.render },
  { pattern: "practice", name: "practice", render: practice.render },
  { pattern: "progress", name: "progress", render: progress.render },
  { pattern: "history/item/:item_id", name: "history", render: history.render },
  { pattern: "history/unit/:unit_id", name: "history", render: history.render },
  { pattern: "plan", name: "plan", render: plan.render },
  { pattern: "plan/time", name: "time", render: time.render },
  { pattern: "corpus", name: "corpus", render: corpus.render },
  { pattern: "source/:item_id", name: "source", render: source.render },
  { pattern: "paths", name: "paths", render: paths.render },
  { pattern: "paths/plugins", name: "plugins", render: plugins.render },
];

startOfflineBanner();
const navigation = startNav(document.querySelector("[data-testid=nav]"));
start(ROUTES, navigation.setCurrent);

activeContext()
  .then((active) => active.subject_id && startHeartbeat({ subjectId: active.subject_id }))
  .catch(() => undefined);

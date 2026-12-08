import { startNav } from "./nav.js";
import { startOfflineBanner } from "./offline.js";
import { renderEmptySection, start } from "./router.js";
import * as listen from "./sections/listen.js";
import * as watch from "./sections/watch.js";
import * as recall from "./sections/recall.js";
import * as write from "./sections/write.js";
import * as practice from "./sections/practice.js";
import * as progress from "./sections/progress.js";
import * as history from "./sections/history.js";
import * as plan from "./sections/plan.js";
import * as corpus from "./sections/corpus.js";
import * as source from "./sections/source.js";
import * as paths from "./sections/paths.js";
import * as plugins from "./sections/plugins.js";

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

const ROUTES = [
  { pattern: "today", name: "today", render: today.render },
  { pattern: "read/:unit_id", name: "read", render: read.render },
  { pattern: "listen", name: "listen", render: listen.render },
  { pattern: "watch/:unit_id", name: "watch", render: watch.render },
  { pattern: "review", name: "review", render: review.render },
  { pattern: "recall/:unit_id", name: "recall", render: recall.render },
  { pattern: "write/:unit_id", name: "write", render: write.render },
  { pattern: "item/:item_id", name: "item", render: item.render },
  { pattern: "practice", name: "practice", render: practice.render },
  { pattern: "progress", name: "progress", render: progress.render },
  { pattern: "history/item/:item_id", name: "history", render: history.render },
  { pattern: "history/unit/:unit_id", name: "history", render: history.render },
  { pattern: "plan", name: "plan", render: plan.render },
  { pattern: "corpus", name: "corpus", render: corpus.render },
  { pattern: "source/:item_id", name: "source", render: source.render },
  { pattern: "paths", name: "paths", render: paths.render },
  { pattern: "paths/plugins", name: "plugins", render: plugins.render },
];

startOfflineBanner();
const navigation = startNav(document.querySelector("[data-testid=nav]"));
start(ROUTES, navigation.setCurrent);

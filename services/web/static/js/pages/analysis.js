import { h } from "../ui.js";
import { renderMovingAverage } from "./moving_average.js";

const TABS = [{ path: "/analysis/moving-average", label: "Moving Average", render: renderMovingAverage }];

/** Analysis page: sub-tab bar + the active analysis. Returns a cleanup fn. */
export function renderAnalysis(root, path) {
  const tab = TABS.find((t) => t.path === path) ?? TABS[0];
  const body = h("div", { class: "subpage" });
  root.replaceChildren(
    h("nav", { class: "subtabs" },
      TABS.map((t) => h("a", { href: "#" + t.path, class: t === tab ? "active" : "" }, t.label))),
    body);
  return tab.render(body);
}

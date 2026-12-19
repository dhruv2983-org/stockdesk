import { h } from "../ui.js";

export function renderHome(root, me) {
  root.replaceChildren(
    h("div", { class: "welcome" },
      h("h2", {}, `Welcome, ${me.name}`),
      h("p", { class: "muted" }, "Open the Analysis tab to build and track your stock views.")));
}

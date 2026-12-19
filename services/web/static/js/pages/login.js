import { api, loginUrl } from "../api.js";
import { h } from "../ui.js";

export async function renderLogin(root, params) {
  const buttons = h("div", { class: "providers" }, h("span", { class: "muted" }, "Loading…"));
  const error = params.get("error");
  root.replaceChildren(
    h("div", { class: "login" },
      h("div", { class: "login-card" },
        h("h1", {}, "stockdesk"),
        h("p", { class: "muted" }, "Sign in to continue"),
        error && h("p", { class: "dn" }, `Login failed: ${error}`),
        buttons)));
  try {
    const providers = await api("/auth/providers");
    buttons.replaceChildren(...providers.map((p) =>
      h("a", { class: "btn primary", href: loginUrl(p.name) }, `Login with ${p.label}`)));
    if (!providers.length) buttons.replaceChildren(h("span", { class: "dn" }, "No login provider is configured."));
  } catch (e) {
    buttons.replaceChildren(h("span", { class: "dn" }, `Cannot reach the API: ${e.message}`));
  }
}

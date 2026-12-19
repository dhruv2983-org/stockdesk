import { api } from "./api.js";
import { h } from "./ui.js";
import { renderAnalysis } from "./pages/analysis.js";
import { renderHome } from "./pages/home.js";
import { renderStock } from "./pages/stock.js";
import { renderLogin } from "./pages/login.js";

const app = document.getElementById("app");
let me = null;
let cleanup = null;

const parseHash = () => {
  const [path, qs] = (location.hash.slice(1) || "/home").split("?");
  return { path, params: new URLSearchParams(qs || "") };
};

function shell(path) {
  const nav = (href, label, active) => h("a", { href: "#" + href, class: active ? "active" : "" }, label);
  const content = h("main", { class: "content" });
  app.replaceChildren(
    h("header", { class: "topbar" },
      h("strong", { class: "brand" }, "stockdesk"),
      h("nav", { class: "tabs" }, nav("/home", "Home", path === "/home"), nav("/analysis", "Analysis", path.startsWith("/analysis") || path === "/stock")),
      h("span", { class: "spacer" }),
      h("span", { class: "muted" }, me.name),
      h("button", { class: "btn", onclick: logout }, "Logout")),
    content);
  return content;
}

async function logout() {
  await api("/auth/logout", { method: "POST" }).catch(() => {});
  me = null;
  location.hash = "#/login";
  route();
}

function route() {
  cleanup?.(); cleanup = null;
  const { path, params } = parseHash();
  if (!me) {
    if (path !== "/login") { location.hash = "#/login"; return; }
    renderLogin(app, params);
  } else if (path === "/login") {
    location.hash = "#/home";
  } else if (path === "/stock") {
    cleanup = renderStock(shell(path), params);
  } else if (path.startsWith("/analysis")) {
    cleanup = renderAnalysis(shell(path), path === "/analysis" ? "/analysis/moving-average" : path);
  } else {
    renderHome(shell("/home"), me);
  }
}

window.addEventListener("hashchange", route);
window.addEventListener("auth:required", () => { me = null; route(); });
api("/auth/me").then((u) => { me = u; }).catch(() => { me = null; }).finally(route);

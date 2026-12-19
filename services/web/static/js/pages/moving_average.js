import { api } from "../api.js";
import { fmt, h } from "../ui.js";

const LAST_VIEW = "stockdesk.ma.view";
const TERMS = ["short", "mid", "long"];
const MA_PERIODS = ["5", "20", "50", "200"];
const MA_POLL_MS = 3000;
const SPOT_POLL_MS = 10000;

/** Analysis → Moving Average. Returns a cleanup fn that stops polling. */
export function renderMovingAverage(root) {
  const st = { views: [], viewId: null, rows: [], pending: 0, spot: {}, dragFrom: null };
  let maTimer = null, spotTimer = null, searchTimer = null, dead = false;

  // ---------- skeleton ----------
  const viewSelect = h("select", { class: "input", onchange: () => openView(+viewSelect.value) });
  const status = h("span", { class: "muted" });
  const results = h("ul", { class: "results", hidden: true });
  const search = h("input", { class: "input", placeholder: "Add stock… (symbol or name)", autocomplete: "off", oninput: onSearch });
  const tbody = h("tbody");
  const toolbar = h("div", { class: "toolbar" },
    viewSelect,
    h("button", { class: "btn", onclick: openImport }, "Import index"),
    h("button", { class: "btn", onclick: renameView }, "Rename"),
    h("button", { class: "btn", onclick: deleteView }, "Delete"),
    h("button", { class: "btn", onclick: forceRefresh }, "Recalculate"),
    h("span", { class: "spacer" }), status,
    h("div", { class: "addbox" }, search, results));
  const table = h("div", { class: "tablewrap" }, h("table", { class: "ma" }, tableHead(), tbody));
  const empty = h("div", { class: "empty", hidden: true },
    h("p", {}, "No views yet. Import an index such as NIFTY 50 to get started."),
    h("button", { class: "btn primary", onclick: openImport }, "Import index"));
  const dialog = h("dialog");
  root.replaceChildren(toolbar, table, empty, dialog);

  // ---------- data ----------
  async function loadViews(select) {
    st.views = await api("/views");
    viewSelect.replaceChildren(...st.views.map((v) =>
      h("option", { value: v.id }, `${v.name} (${v.stocks})`)));
    const want = select ?? +localStorage.getItem(LAST_VIEW);
    const pick = st.views.find((v) => v.id === want) ?? st.views[0];
    empty.hidden = !!pick; table.hidden = !pick; toolbar.classList.toggle("nodata", !pick);
    if (pick) { viewSelect.value = pick.id; await openView(pick.id); } else { st.viewId = null; stopTimers(); status.textContent = ""; }
  }

  async function openView(id) {
    st.viewId = id; localStorage.setItem(LAST_VIEW, id); st.spot = {};
    await loadTable();
    pollSpot();
  }

  async function loadTable() {
    if (st.viewId == null || dead) return;
    const id = st.viewId;
    const d = await api(`/analysis/moving-average/${id}`);
    if (id !== st.viewId) return;                      // user switched views meanwhile
    st.rows = d.rows; st.pending = d.pending;
    renderRows();
    clearTimeout(maTimer);
    if (d.pending > 0) maTimer = setTimeout(() => loadTable().catch(showError), MA_POLL_MS);
  }

  async function pollSpot() {
    clearTimeout(spotTimer);
    if (st.viewId == null || dead) return;
    try { st.spot = await api(`/analysis/moving-average/${st.viewId}/spot`); renderRows(); } catch (e) { showError(e); }
    spotTimer = setTimeout(pollSpot, SPOT_POLL_MS);
  }

  const stopTimers = () => { clearTimeout(maTimer); clearTimeout(spotTimer); };
  const showError = (e) => { status.textContent = e.message; status.className = "dn"; };

  // ---------- table ----------
  function tableHead() {
    const th = (text, attrs = {}) => h("th", attrs, text);
    return h("thead", {},
      h("tr", {}, th("", { rowspan: 2, class: "grip" }), th("RANK", { rowspan: 2 }), th("STOCK", { rowspan: 2 }), th("SPOT PRICE", { rowspan: 2, class: "r" }),
        th("Moving Average", { colspan: 5, class: "group" }), th("Golden Crossovers", { colspan: 3, class: "group" }),
        th("Death Cross Overs", { colspan: 3, class: "group" }), th("", { rowspan: 2 })),
      h("tr", {}, MA_PERIODS.map((p) => th(`MA${p}`, { class: "r" })), th("Last Crossed On", { class: "r" }),
        [0, 1].flatMap(() => ["Short Term", "Mid Term", "Long Term"].map((t) => th(t, { class: "r" })))));
  }

  function renderRows() {
    const n = st.rows.length;
    status.className = "muted";
    status.textContent = st.pending ? `Calculating moving averages… ${st.pending} left` : `${n} stocks`;
    tbody.replaceChildren(...st.rows.map((r, i) => row(r, i, n)));
  }

  function row(r, i, n) {
    const spot = st.spot[r.instrument_key];
    const maCell = (p) => {
      const v = r.ma[p];
      if (r.status === "pending") return h("td", { class: "r muted" }, "…");
      const cls = v == null || spot == null ? "" : spot >= v ? "up" : "dn";   // price above/below the MA
      return h("td", { class: `r ${cls}` }, fmt(v));
    };
    const crossCell = (map, term, cls) => h("td", { class: `r ${map[term] != null ? cls : ""}` }, map[term] != null ? `${map[term]}d` : "");
    const rank = h("input", { class: "rank", type: "number", min: 1, max: n, value: r.rank, onchange: (e) => moveRow(i, +e.target.value - 1) });
    return h("tr", {
      draggable: "true",
      ondragstart: () => { st.dragFrom = i; },
      ondragover: (e) => { e.preventDefault(); e.currentTarget.classList.add("over"); },
      ondragleave: (e) => e.currentTarget.classList.remove("over"),
      ondrop: (e) => { e.preventDefault(); e.currentTarget.classList.remove("over"); if (st.dragFrom != null) moveRow(st.dragFrom, i); st.dragFrom = null; },
    },
      h("td", { class: "grip", title: "Drag to reorder" }, "⋮⋮"),
      h("td", {}, rank),
      h("td", { title: r.name }, h("a", { class: "sym", href: `#/stock?key=${encodeURIComponent(r.instrument_key)}` }, r.symbol)),
      h("td", { class: "r" }, fmt(spot)),
      MA_PERIODS.map(maCell),
      lastCrossCell(r),
      TERMS.map((t) => crossCell(r.golden, t, "up")),
      TERMS.map((t) => crossCell(r.death, t, "dn")),
      h("td", {}, h("button", { class: "x", title: "Remove from view", onclick: () => removeStock(r) }, "✕")));
  }

  function lastCrossCell(r) {
    const c = r.last_cross;
    if (!c) return h("td", { class: "r muted" }, r.status === "pending" ? "…" : "–");
    const date = new Date(c.date).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "2-digit" });
    return h("td", { class: "r", title: `${c.pair} ${c.type} cross` },
      date, " ", h("span", { class: c.type === "golden" ? "up" : "dn" }, `${c.pair} ${c.type === "golden" ? "▲" : "▼"}`));
  }

  async function moveRow(from, to) {
    to = Math.max(0, Math.min(st.rows.length - 1, to));
    if (from === to || Number.isNaN(to)) { renderRows(); return; }
    const [moved] = st.rows.splice(from, 1);
    st.rows.splice(to, 0, moved);
    st.rows.forEach((r, i) => { r.rank = i + 1; });
    renderRows();
    try { await api(`/views/${st.viewId}/order`, { method: "PUT", body: { instrument_keys: st.rows.map((r) => r.instrument_key) } }); }
    catch (e) { showError(e); loadTable(); }
  }

  async function removeStock(r) {
    await api(`/views/${st.viewId}/stocks?instrument_key=${encodeURIComponent(r.instrument_key)}`, { method: "DELETE" });
    await loadViews(st.viewId);
  }

  // ---------- add stock ----------
  function onSearch() {
    clearTimeout(searchTimer);
    const q = search.value.trim();
    if (!q) { results.hidden = true; return; }
    searchTimer = setTimeout(async () => {
      const found = await api(`/instruments/search?q=${encodeURIComponent(q)}`).catch(() => []);
      const have = new Set(st.rows.map((r) => r.instrument_key));
      results.replaceChildren(...found.filter((f) => !have.has(f.instrument_key)).map((f) =>
        h("li", { onclick: () => addStock(f) }, h("b", {}, f.symbol), ` ${f.name}`)));
      results.hidden = !results.childNodes.length;
    }, 200);
  }

  async function addStock(f) {
    results.hidden = true; search.value = "";
    await api(`/views/${st.viewId}/stocks`, { method: "POST", body: { instrument_key: f.instrument_key } });
    await loadViews(st.viewId);
  }

  // ---------- view actions ----------
  async function renameView() {
    const cur = st.views.find((v) => v.id === st.viewId);
    const name = prompt("Rename view", cur?.name ?? "")?.trim();
    if (!name || name === cur?.name) return;
    try { await api(`/views/${st.viewId}`, { method: "PATCH", body: { name } }); await loadViews(st.viewId); } catch (e) { showError(e); }
  }

  async function deleteView() {
    const cur = st.views.find((v) => v.id === st.viewId);
    if (!cur || !confirm(`Delete view "${cur.name}"? This cannot be undone.`)) return;
    await api(`/views/${st.viewId}`, { method: "DELETE" });
    await loadViews();
  }

  async function forceRefresh() {
    await api(`/analysis/moving-average/${st.viewId}/refresh`, { method: "POST" });
    await loadTable();
  }

  async function openImport() {
    const indices = await api("/views/indices");
    const idx = h("select", { class: "input" }, indices.map((i) => h("option", { value: i.id }, i.label)));
    const name = h("input", { class: "input", value: indices[0].label });
    const msg = h("p", { class: "muted" }, "Stocks are added in the index's own order; you can re-rank them afterwards.");
    idx.onchange = () => { name.value = idx.options[idx.selectedIndex].text; };
    const save = h("button", { class: "btn primary", onclick: async () => {
      save.disabled = true; msg.className = "muted"; msg.textContent = "Importing from NSE…";
      try {
        const res = await api("/views/import", { method: "POST", body: { index: idx.value, name: name.value } });
        dialog.close();
        await loadViews(res.id);
        if (res.skipped.length) status.textContent = `Imported ${res.imported}; ${res.skipped.length} not found on Upstox: ${res.skipped.slice(0, 5).join(", ")}${res.skipped.length > 5 ? "…" : ""}`;
      } catch (e) { msg.className = "dn"; msg.textContent = e.message; save.disabled = false; }
    } }, "Import & save view");
    dialog.replaceChildren(
      h("h3", {}, "Import index"),
      h("label", {}, "Index", idx), h("label", {}, "View name", name), msg,
      h("div", { class: "actions" }, h("button", { class: "btn", onclick: () => dialog.close() }, "Cancel"), save));
    dialog.showModal();
  }

  loadViews().catch(showError);
  return () => { dead = true; stopTimers(); clearTimeout(searchTimer); };
}

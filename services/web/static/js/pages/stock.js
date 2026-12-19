import { api } from "../api.js";
import { ChartPanel } from "../chart.js";
import { fmt, h } from "../ui.js";

const QUOTE_POLL_MS = 2000;
const INTERVALS = [["1minute", "1m"], ["30minute", "30m"], ["day", "1D"]];
const PAGE_DAYS = { "1minute": 7, "30minute": 60, "day": 730 };   // calendar days fetched per scroll-back page
const money = (n) => (n == null ? "–" : "₹" + fmt(n));

/** Stock details: live quote, chart with MAs, MA/cross summary, and a broker-style order ticket. */
export function renderStock(root, params) {
  const key = params.get("key");
  const st = { interval: "day", side: "BUY", ltp: null, ticket: null, stock: null };
  let paging = { loading: false, exhausted: false, empty: 0, cursor: null };   // state of loading older history
  let timer = null, dead = false;

  // ---------- header ----------
  const title = h("h2", {}), subtitle = h("span", { class: "muted" });
  const price = h("b", { class: "ltp" }), change = h("span", {});
  const stats = h("div", { class: "stats" });
  const head = h("div", { class: "s-head" }, h("div", {}, title, subtitle), h("div", { class: "pricebox" }, price, change));

  // ---------- chart ----------
  const chartEl = h("div", { class: "bigchart" });
  const note = h("span", { class: "muted small" });
  const maBtn = h("button", { class: "btn small", title: "Show 5/20/50/200 moving averages", onclick: () => toggleMA() }, "MA");
  const ivl = h("div", { class: "seg" }, INTERVALS.map(([v, label]) =>
    h("button", { class: "btn small" + (v === st.interval ? " active" : ""), onclick: (e) => setInterval_(v, e.currentTarget) }, label)));
  const maStrip = h("div", { class: "mastrip" });
  const chartCard = h("section", { class: "card" }, h("div", { class: "charthead" }, ivl, note, h("span", { class: "spacer" }), maBtn), chartEl, maStrip);
  const chart = new ChartPanel(chartEl);
  chart.onNeedMore = () => loadOlder();

  // ---------- order ticket ----------
  const sideBtn = (side) => h("button", { type: "button", class: `side ${side.toLowerCase()}`, onclick: () => setSide(side) }, side === "BUY" ? "Buy" : "Sell");
  const buyBtn = sideBtn("BUY"), sellBtn = sideBtn("SELL");
  const product = h("select", { class: "input" }, h("option", { value: "D" }, "Delivery (CNC)"), h("option", { value: "I" }, "Intraday (MIS)"));
  const orderType = h("select", { class: "input", onchange: syncTicket }, h("option", { value: "MARKET" }, "Market"), h("option", { value: "LIMIT" }, "Limit"));
  const qty = h("input", { class: "input", type: "number", min: 1, value: 1, oninput: syncTicket });
  const limit = h("input", { class: "input", type: "number", min: 0, step: "0.05", oninput: syncTicket });
  const approx = h("b", {}), margin = h("span", {}), caps = h("p", { class: "muted small" });
  const modeBadge = h("span", { class: "badge" });
  const submit = h("button", { class: "btn primary wide", type: "submit" });
  const msg = h("p", { class: "msg" });
  const row = (label, el) => h("label", { class: "trow" }, h("span", { class: "muted" }, label), el);
  const form = h("form", { class: "ticket-form", onsubmit: (e) => { e.preventDefault(); confirmOrder(); } },
    h("div", { class: "sides" }, buyBtn, sellBtn),
    row("Product", product), row("Order type", orderType), row("Quantity", qty), row("Price", limit),
    h("div", { class: "trow" }, h("span", { class: "muted" }, "Approx. value"), approx),
    h("div", { class: "trow" }, h("span", { class: "muted" }, "Available margin"), margin),
    submit, msg, caps);
  const ticketCard = h("aside", { class: "card ticket" }, h("div", { class: "charthead" }, h("h3", {}, "Order"), modeBadge), form);

  // ---------- orders table ----------
  const ordersBody = h("tbody");
  const ordersCard = h("section", { class: "card" }, h("h3", {}, "Your orders in this stock"),
    h("table", { class: "ma" }, h("thead", {}, h("tr", {}, ["Time", "Mode", "Side", "Product", "Type", "Qty", "Price", "Status", "Note"].map((c) => h("th", {}, c)))), ordersBody));
  const dialog = h("dialog");

  root.replaceChildren(h("div", { class: "stock" },
    h("a", { class: "back", href: "#/analysis/moving-average" }, "← Moving Average"),
    head, stats, h("div", { class: "s-grid" }, chartCard, ticketCard), ordersCard, dialog));

  // ---------- behaviour ----------
  function setSide(side) {
    st.side = side;
    buyBtn.classList.toggle("on", side === "BUY"); sellBtn.classList.toggle("on", side === "SELL");
    submit.className = `btn wide ${side === "BUY" ? "buy" : "sell"}`;
    syncTicket();
  }

  function refPrice() { return orderType.value === "LIMIT" ? +limit.value || null : st.ltp; }

  function syncTicket() {
    limit.disabled = orderType.value !== "LIMIT";
    if (limit.disabled) limit.value = st.ltp == null ? "" : st.ltp;
    const p = refPrice(), q = +qty.value || 0;
    approx.textContent = p && q ? money(p * q) : "–";
    submit.textContent = `${st.side === "BUY" ? "Buy" : "Sell"} ${st.stock?.symbol ?? ""}`;
  }

  function toggleMA() {
    chart.setMA(!chart.maOn); maBtn.classList.toggle("active", chart.maOn);
  }

  async function setInterval_(v, btn) {
    st.interval = v;
    for (const b of ivl.children) b.classList.toggle("active", b === btn);
    await loadChart();
  }

  /** Scroll-back paging: fetch the next older window and splice it in. */
  async function loadOlder() {
    const p = paging;
    if (p.loading || p.exhausted || !chart.bars.length) return;
    p.loading = true; note.textContent = "Loading older data…";
    try {
      if (p.cursor == null) {                    // first page: the day before the oldest bar we have
        const first = chart.bars[0].time;
        const day = typeof first === "string" ? first : new Date(first * 1000).toISOString().slice(0, 10);
        p.cursor = Date.parse(day) - 86400000;
      }
      const days = PAGE_DAYS[st.interval], to = new Date(p.cursor).toISOString().slice(0, 10);
      const older = await api(`/stocks/candles?instrument_key=${encodeURIComponent(key)}&interval=${st.interval}&days=${days}&to=${to}`);
      if (paging !== p) return;                  // interval changed meanwhile
      p.cursor -= days * 86400000 + 86400000;    // next page ends the day before this one starts
      if (chart.prepend(older)) p.empty = 0;
      else if (++p.empty >= 2) { p.exhausted = true; note.textContent = "Start of available data"; return; }   // two empty pages in a row
      note.textContent = "";
    } catch (e) { if (paging === p) note.textContent = `Could not load older data: ${e.message}`; }
    finally { p.loading = false; }
  }

  async function loadChart() {
    paging = { loading: false, exhausted: false, empty: 0, cursor: null }; note.textContent = "";
    try { chart.load(await api(`/stocks/candles?instrument_key=${encodeURIComponent(key)}&interval=${st.interval}`), st.interval); }
    catch (e) { chart.load([], st.interval); msg.textContent = e.message; msg.className = "msg dn"; }
  }

  function paintQuote(q) {
    st.ltp = q.ltp;
    price.textContent = fmt(q.ltp);
    const up = (q.change ?? 0) >= 0;
    change.className = up ? "up" : "dn";
    change.textContent = q.change == null ? "" : `${up ? "+" : ""}${fmt(q.change)} (${up ? "+" : ""}${fmt(q.change_pct)}%)`;
    syncTicket();
  }

  function paintStats(d) {
    const q = d.quote;
    const cells = [["Open", fmt(q.open)], ["High", fmt(q.high)], ["Low", fmt(q.low)], ["Prev. close", fmt(q.prev_close)],
      ["Volume", q.volume == null ? "–" : Number(q.volume).toLocaleString("en-IN")], ["52W high", fmt(d.year.high)], ["52W low", fmt(d.year.low)]];
    stats.replaceChildren(...cells.map(([k, v]) => h("div", { class: "stat" }, h("span", { class: "muted" }, k), h("b", {}, v))));
  }

  function paintMA(ma) {
    if (ma.status !== "ok") { maStrip.replaceChildren(h("span", { class: "muted" }, ma.status === "pending" ? "Calculating moving averages…" : "Moving averages unavailable")); return; }
    const spot = st.ltp;
    const chips = Object.entries(ma.ma).map(([p, v]) =>
      h("span", { class: `chip ${v == null || spot == null ? "" : spot >= v ? "up" : "dn"}` }, `MA${p} `, h("b", {}, fmt(v))));
    const terms = [["short", "5/20"], ["mid", "20/50"], ["long", "50/200"]].map(([t, pair]) => {
      const g = ma.golden[t], dth = ma.death[t];
      const txt = g != null ? `▲ golden ${g}d ago` : dth != null ? `▼ death ${dth}d ago` : "no cross";
      return h("span", { class: `chip ${g != null ? "up" : dth != null ? "dn" : ""}`, title: `${pair} crossover` }, `${pair} `, h("b", {}, txt));
    });
    const lc = ma.last_cross;
    const last = lc ? h("span", { class: "muted" }, `Last crossed on ${new Date(lc.date).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" })} (${lc.pair} ${lc.type})`) : null;
    maStrip.replaceChildren(...chips, ...terms, last);
  }

  async function loadOrders() {
    const rows = await api(`/orders?instrument_key=${encodeURIComponent(key)}`);
    ordersBody.replaceChildren(...(rows.length ? rows.map((o) => h("tr", {},
      h("td", {}, new Date(o.created_at).toLocaleString("en-IN", { dateStyle: "short", timeStyle: "short" })),
      h("td", {}, h("span", { class: "badge" + (o.mode === "live" ? " live" : "") }, o.mode.toUpperCase())),
      h("td", { class: o.side === "BUY" ? "up" : "dn" }, o.side), h("td", {}, o.product === "D" ? "Delivery" : "Intraday"), h("td", {}, o.order_type),
      h("td", { class: "r" }, o.quantity), h("td", { class: "r" }, fmt(o.fill_price ?? (o.price > 0 ? o.price : null))),
      h("td", { class: o.status === "REJECTED" ? "dn" : "" }, o.status), h("td", { class: "muted" }, o.message))) :
      [h("tr", {}, h("td", { colspan: 9, class: "muted" }, "No orders yet."))]));
  }

  // ---------- placing an order ----------
  function confirmOrder() {
    const q = +qty.value, p = refPrice();
    msg.textContent = ""; msg.className = "msg";
    if (!q || q < 1) { msg.textContent = "Enter a quantity."; msg.className = "msg dn"; return; }
    if (orderType.value === "LIMIT" && !p) { msg.textContent = "Enter a limit price."; msg.className = "msg dn"; return; }
    const live = st.ticket.mode === "live";
    const ack = h("input", { type: "checkbox", onchange: () => { go.disabled = !ack.checked; } });
    const go = h("button", { class: `btn ${st.side === "BUY" ? "buy" : "sell"}`, disabled: live, onclick: () => { dialog.close(); place(q, p); } }, `Confirm ${st.side}`);
    dialog.replaceChildren(
      h("h3", {}, `${st.side === "BUY" ? "Buy" : "Sell"} ${st.stock.symbol}`),
      h("p", {}, `${q} × ${orderType.value === "LIMIT" ? "LIMIT @ " + fmt(p) : "MARKET (≈ " + fmt(p) + ")"} · ${product.value === "D" ? "Delivery" : "Intraday"}`),
      h("p", {}, "Approx. value ", h("b", {}, money(q * p))),
      h("p", { class: live ? "dn" : "muted" }, live ? "LIVE mode: this sends a real order to your broker." : "PAPER mode: simulated fill, no real order."),
      ...(live ? [h("label", { class: "ack" }, ack, " I understand this places a real order.")] : []),
      h("div", { class: "actions" }, h("button", { class: "btn", onclick: () => dialog.close() }, "Cancel"), go));
    dialog.showModal();
  }

  async function place(q, p) {
    submit.disabled = true;
    try {
      const o = await api("/orders", { method: "POST", body: { instrument_key: key, side: st.side, quantity: q,
        order_type: orderType.value, product: product.value, price: orderType.value === "LIMIT" ? p : 0, confirm: true } });
      msg.textContent = `${o.status}: ${o.side} ${o.quantity} ${o.symbol}${o.fill_price ? " @ " + fmt(o.fill_price) : ""}`; msg.className = "msg up";
      await loadOrders();
    } catch (e) { msg.textContent = e.message; msg.className = "msg dn"; }
    submit.disabled = false;
  }

  // ---------- live quote polling ----------
  async function poll() {
    clearTimeout(timer);
    if (dead) return;
    if (!document.hidden) {
      try { const q = await api(`/stocks/quote?instrument_key=${encodeURIComponent(key)}`); if (!dead) { paintQuote(q); chart.tick(q.ltp); } }
      catch { /* transient; next tick retries (auth failures redirect to login) */ }
    }
    timer = setTimeout(poll, QUOTE_POLL_MS);
  }

  async function init() {
    try {
      const [d, ticket] = await Promise.all([api(`/stocks/detail?instrument_key=${encodeURIComponent(key)}`), api("/orders/ticket")]);
      st.stock = d.instrument; st.ticket = ticket;
      title.textContent = d.instrument.symbol; subtitle.textContent = ` ${d.instrument.name}`;
      modeBadge.textContent = ticket.mode.toUpperCase(); modeBadge.className = "badge" + (ticket.mode === "live" ? " live" : "");
      margin.textContent = ticket.available_margin == null ? (ticket.mode === "paper" ? "Paper account" : "–") : money(ticket.available_margin);
      caps.textContent = `Per-order limits: ${money(ticket.max_order_value)} or ${ticket.max_order_qty} shares.`;
      paintQuote(d.quote); paintStats(d); paintMA(d.moving_average); setSide("BUY");
      await Promise.all([loadChart(), loadOrders()]);
      poll();
    } catch (e) { title.textContent = "Could not load this stock"; subtitle.textContent = ` ${e.message}`; }
  }

  init();
  return () => { dead = true; clearTimeout(timer); chart.api.remove(); };
}

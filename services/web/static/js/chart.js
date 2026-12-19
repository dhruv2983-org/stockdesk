import { fmt } from "./ui.js";

const MA_DEFS = [{ p: 5, color: "#f59e0b" }, { p: 20, color: "#22d3ee" }, { p: 50, color: "#a855f7" }, { p: 200, color: "#e5e7eb" }];
const STEP = { "1minute": 60, "30minute": 1800 };           // seconds per intraday bar
const istDay = (ms) => new Date(ms + 19800000).toISOString().slice(0, 10);

const sma = (bars, p) => {
  const out = []; let sum = 0;
  bars.forEach((b, i) => { sum += b.close; if (i >= p) sum -= bars[i - p].close; if (i >= p - 1) out.push({ time: b.time, value: sum / p }); });
  return out;
};

/** Candlestick + volume chart with toggleable 5/20/50/200 moving averages and a colour legend. */
export class ChartPanel {
  constructor(el) {
    this.bars = []; this.interval = "day"; this.maOn = false;
    this.api = LightweightCharts.createChart(el, { autoSize: true,
      layout: { background: { color: "#171a21" }, textColor: "#8a91a3" },
      grid: { vertLines: { color: "#20242e" }, horzLines: { color: "#20242e" } },
      timeScale: { timeVisible: true, secondsVisible: false, borderColor: "#262b36" }, rightPriceScale: { borderColor: "#262b36" } });
    this.series = this.api.addCandlestickSeries({ upColor: "#22c55e", downColor: "#ef4444", wickUpColor: "#22c55e", wickDownColor: "#ef4444", borderVisible: false });
    this.vol = this.api.addHistogramSeries({ priceFormat: { type: "volume" }, priceScaleId: "vol", color: "#3b4252" });
    this.api.priceScale("vol").applyOptions({ scaleMargins: { top: 0.8, bottom: 0 } });
    this.ma = MA_DEFS.map((d) => ({ ...d, latest: null, series: this.api.addLineSeries({ color: d.color, lineWidth: 2, visible: false,
      priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false }) }));

    el.style.position = "relative";
    this.legend = document.createElement("div"); this.legend.className = "legend"; this.legend.hidden = true;
    for (const m of this.ma) {
      const dot = document.createElement("i"); dot.style.background = m.color;
      const label = document.createElement("em"); label.textContent = `MA${m.p}`;
      m.val = document.createElement("b");
      const s = document.createElement("span"); s.append(dot, label, m.val); this.legend.appendChild(s);
    }
    el.appendChild(this.legend);
    this.api.subscribeCrosshairMove((p) => this.paintLegend(p));
    this.onNeedMore = null;          // set by the page: called when the user scrolls near the oldest bar
    this.api.timeScale().subscribeVisibleLogicalRangeChange((r) => { if (r && r.from < 20) this.onNeedMore?.(); });
  }

  paintLegend(p) {
    for (const m of this.ma) {
      const hover = p && p.time !== undefined ? p.seriesData.get(m.series)?.value : undefined;
      m.val.textContent = (hover ?? m.latest) == null ? "" : fmt(hover ?? m.latest);
    }
  }

  setMA(on) { this.maOn = on; this.legend.hidden = !on; for (const m of this.ma) m.series.applyOptions({ visible: on }); }

  paintAll() {
    const bars = this.bars;
    this.series.setData(bars);
    this.vol.setData(bars.map((b) => ({ time: b.time, value: b.volume, color: b.close >= b.open ? "#22c55e55" : "#ef444455" })));
    for (const m of this.ma) { const d = sma(bars, m.p); m.latest = d.at(-1)?.value ?? null; m.series.setData(d); }
    this.paintLegend(null);
  }

  load(bars, interval) {
    this.bars = bars; this.interval = interval;
    this.paintAll();
    const ts = this.api.timeScale();
    if (interval === "day" && bars.length > 250) ts.setVisibleLogicalRange({ from: bars.length - 250, to: bars.length + 3 }); else ts.fitContent();
  }

  /** Add older bars in front without moving what the user is looking at. Returns how many were new. */
  prepend(older) {
    const first = this.bars[0]?.time;
    const fresh = older.filter((b) => first === undefined || b.time < first);   // times sort the same way within an interval
    if (!fresh.length) return 0;
    const ts = this.api.timeScale(), view = ts.getVisibleLogicalRange();
    this.bars = fresh.concat(this.bars);
    this.paintAll();
    if (view) ts.setVisibleLogicalRange({ from: view.from + fresh.length, to: view.to + fresh.length });
    return fresh.length;
  }

  /** Fold a live price into the last bar (or open a new one when the interval rolls over). */
  tick(price, tsMs = Date.now()) {
    if (!this.bars.length) return;
    const step = STEP[this.interval];
    const time = this.interval === "day" ? istDay(tsMs) : Math.floor((tsMs / 1000 + 19800) / step) * step;
    const last = this.bars.at(-1);
    if (last.time === time) { last.high = Math.max(last.high, price); last.low = Math.min(last.low, price); last.close = price; }
    else if (time > last.time) this.bars.push({ time, open: price, high: price, low: price, close: price, volume: 0 });
    else return;
    const b = this.bars.at(-1);
    this.series.update({ time: b.time, open: b.open, high: b.high, low: b.low, close: b.close });
    for (const m of this.ma) if (this.bars.length >= m.p) {
      let s = 0; for (let i = this.bars.length - m.p; i < this.bars.length; i++) s += this.bars[i].close;
      m.latest = s / m.p; m.series.update({ time: b.time, value: m.latest });
    }
    this.paintLegend(null);
  }
}

"""Build a single-file local version of the glass dashboard: open the result in any browser, no server
and no internet needed.

The dashboard normally runs inside the Claude artifact runtime, which provides `dash` (data sources,
calculations, drawings). Here a small stand-in for that runtime is inlined, together with d3 and a
snapshot of every data source the page reads.

Usage:  python portfolio/dashboard-glass/standalone/build_standalone.py <d3.min.js>
        (build portfolio/dashboard-glass/index.html with ../build.py first)
Writes  portfolio/dashboard-glass/standalone/finmonitor-uzbekistan.html
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
GLASS = HERE.parent
ROOT = GLASS.parents[1]
D3 = Path(sys.argv[1]).read_text(encoding="utf-8")

SOURCES = {  # data source id -> file with {"rows": [...]}
    "monthly": "uz-inflation-forecast/results/dashboard/monthly.json",
    "cbu_vs_model": "uz-inflation-forecast/results/dashboard/cbu_vs_model.json",
    "accuracy": "uz-inflation-forecast/results/dashboard/accuracy.json",
    "forecast": "uz-inflation-forecast/results/dashboard/forecast.json",
    "banks_monthly": "uz-bank-early-warning/results/dashboard/banks_monthly.json",
    "risk_ranking": "uz-bank-early-warning/results/dashboard/risk_ranking.json",
    "evaluation": "uz-bank-early-warning/results/dashboard/evaluation.json",
    "uzonia_daily": "uz-cbu-policy-transmission/results/dashboard/uzonia_daily.json",
    "monthly_rates": "uz-cbu-policy-transmission/results/dashboard/monthly_rates.json",
    "uzonia_events": "uz-cbu-policy-transmission/results/dashboard/uzonia_events.json",
    "decisions": "uz-cbu-policy-transmission/results/dashboard/decisions.json",
    "bank_logos": "portfolio/dashboard-glass/logos/bank_logos.dataset.json",
}
KEEP = {"banks_monthly": ["bank_id", "date", "state_owned", "loans_npl_base", "npl"]}  # only what the page reads

RUNTIME = r"""
/* Stand-in for the dashboard runtime: data sources, calculations and drawings. */
(() => {
  const DATA = window.__DATA, calcs = {}, draws = {}, listeners = [], cache = {};
  function compute(id) {
    if (cache[id]) return cache[id];
    if (DATA[id]) return (cache[id] = { status: "ok", data: DATA[id] });
    const c = calcs[id];
    if (!c) return { status: "missing", data: null };
    const ins = c.inputs.map(compute);
    if (ins.some((x) => x.status !== "ok")) return { status: "error", data: null };
    try { return (cache[id] = { status: "ok", data: c.fn(...ins.map((x) => x.data)) }); }
    catch (e) { console.error("calc " + id, e); return (cache[id] = { status: "error", data: null }); }
  }
  const shown = (el) => !el.closest("[hidden]");
  function runIn(root, all) {
    listeners.forEach((f) => { try { f(); } catch (e) { console.error(e); } });
    Object.entries(draws).forEach(([name, fns]) => {
      const els = [...(root || document).querySelectorAll(`[data-draw="${name}"]`)];
      els.forEach((el) => { if (all || shown(el)) fns.forEach((f) => { try { f(el); } catch (e) { console.error("draw " + name, e); } }); });
    });
  }
  window.dash = {
    colors: ["#60a5fa", "#ff7a45", "#4ade80", "#a78bfa", "#f472b6", "#22c55e", "#fbbf24", "#f87171"],
    data: (id) => compute(id),
    calc: (id, def) => { calcs[id] = def; },
    onData: (fn) => { listeners.push(fn); },
    draw: (name, fn) => {
      if (fn === undefined) {
        document.querySelectorAll(`[data-draw="${name}"]`).forEach((el) => { if (shown(el)) (draws[name] || []).forEach((f) => { try { f(el); } catch (e) { console.error("draw " + name, e); } }); });
        return;
      }
      (draws[name] = draws[name] || []).push(fn);
    },
    setLink: (id) => { try { history.replaceState(null, "", "#" + id); } catch (e) { /* file:// in some browsers */ } },
    params: () => ({}), setParams: () => {}, resetParams: () => {}, refresh: () => {},
    __start() {
      runIn(document);
      // a section that comes out of `hidden` draws its contents, as in the runtime
      new MutationObserver((ms) => ms.forEach((m) => { if (!m.target.hidden && shown(m.target)) runIn(m.target); }))
        .observe(document.body, { subtree: true, attributes: true, attributeFilter: ["hidden"] });
      let lastW = window.innerWidth, raf = 0;
      window.addEventListener("resize", () => {
        if (window.innerWidth === lastW) return;
        lastW = window.innerWidth;
        cancelAnimationFrame(raf);
        raf = requestAnimationFrame(() => runIn(document));
      });
    },
  };
})();
"""


def main() -> None:
    page = (GLASS / "index.html").read_text(encoding="utf-8")
    scripts = re.findall(r"<script>(.*?)</script>", page, re.S)
    body = re.sub(r"<script>.*?</script>", "", page, flags=re.S)
    body = re.sub(r'<meta name="dash-[^"]+"[^>]*>\s*', "", body)
    data = {}
    for sid, rel in SOURCES.items():
        rows = json.loads((ROOT / rel).read_text(encoding="utf-8"))["rows"]
        if sid in KEEP:
            rows = [{k: r[k] for k in KEEP[sid]} for r in rows]
        data[sid] = rows
    data_js = "window.__DATA = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + ";"
    html = (
        '<!doctype html>\n<html lang="ru">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        "<title>Финансовый монитор Узбекистана</title>\n"
        "<style>html, body { margin: 0; background: #0b1030; } #dash-root { min-height: 100vh; }</style>\n"
        "</head>\n<body>\n<div id=\"dash-root\">\n" + body + "\n</div>\n"
        "<script>" + D3 + "</script>\n<script>" + data_js + "</script>\n<script>" + RUNTIME + "</script>\n"
        + "".join(f"<script>{s}</script>\n" for s in scripts)
        + "<script>dash.__start();</script>\n</body>\n</html>\n"
    )
    out = HERE / "finmonitor-uzbekistan.html"
    out.write_text(html, encoding="utf-8")
    print(f"saved {out.relative_to(ROOT)}: {len(html.encode()) // 1024} KB, {len(data)} data sources")


if __name__ == "__main__":
    main()

"""Assemble the combined dashboard from the three project dashboards.

Each project page becomes a tab; shared ids are renamed with a prefix.
Usage:  python portfolio/dashboard-monitor/build.py [helpers.txt] [pro_css.txt]
Writes portfolio/dashboard-monitor/index.html
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PORT = HERE.parent
HELPERS = Path(sys.argv[1]).read_text(encoding="utf-8")
PRO_CSS = Path(sys.argv[2]).read_text(encoding="utf-8")

PAGES = [  # (tab id, prefix, template)
    ("inflation", "infl", PORT / "dashboard" / "index.template.html"),
    ("banks", "bank", PORT / "dashboard-banks" / "index.template.html"),
    ("rates", "rate", PORT / "dashboard-policy" / "index.template.html"),
]

MONITOR_CSS = """
<style>
.ui-monitor { gap: 22px; }
.ui-monitor > .ui-top-bar .ui-title { font-size: clamp(28px, 1.8vw + 18px, 40px); }
.ui-sub { margin: 6px 0 0; font-size: 15px; color: var(--color-fg-muted); }
.ui-tabs { display: flex; gap: 2px; border-bottom: 1px solid var(--color-border-line); overflow-x: auto; scrollbar-width: none; margin-top: -10px; }
.ui-tabs::-webkit-scrollbar { display: none; }
.ui-tab { appearance: none; background: none; border: 0; border-bottom: 2.5px solid transparent; margin-bottom: -1px; padding: 12px 16px; font: 500 16px/1.2 var(--font-anthropic-sans); color: var(--color-fg-muted); cursor: pointer; white-space: nowrap; }
.ui-tab:hover { color: var(--color-fg); }
.ui-tab.is-active { color: var(--color-fg); border-bottom-color: var(--color-fg); }
.ui-tab:focus-visible { outline: 2px solid var(--color-fg); outline-offset: -3px; border-radius: 4px; }
.ui-tabpanel { display: grid; gap: 28px; min-width: 0; }
.ui-tabpanel[hidden] { display: none; }
.ui-tab-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: baseline; gap: 8px 24px; }
.ui-tab-title { margin: 0; font-family: var(--font-anthropic-serif); font-weight: 400; font-size: clamp(22px, 0.9vw + 17px, 28px); line-height: 1.2; }
.ui-cases { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 300px), 1fr)); gap: 16px; }
.ui-case { gap: 12px; grid-template-rows: auto auto 1fr auto auto auto; }
.ui-case-tag { font-size: 12.5px; color: var(--color-fg-muted); text-transform: uppercase; letter-spacing: 0.06em; }
.ui-case .ui-h2 { font-size: 18px; }
.ui-case-fact { margin: 0; font-size: 15px; color: var(--color-fg-muted); line-height: 1.5; }
.ui-case-fact b { color: var(--color-fg); font-weight: var(--cds-font-weight-medium); font-variant-numeric: tabular-nums; }
.ui-spark { position: relative; min-height: 120px; }
.ui-spark svg { display: block; overflow: visible; }
.ui-spark svg text { fill: var(--cds-text-secondary); font-family: var(--font-anthropic-sans); font-size: 12px; font-variant-numeric: tabular-nums; }
.ui-spark svg text.ui-end { fill: var(--color-fg); font-weight: var(--cds-font-weight-medium); }
.ui-open { justify-self: start; appearance: none; border: 1px solid var(--color-border-line); background: var(--color-bg); color: var(--color-fg); border-radius: 999px; padding: 9px 18px; font: 500 14.5px var(--font-anthropic-sans); cursor: pointer; }
.ui-open:hover { border-color: var(--color-fg); }
.ui-open:focus-visible { outline: 2px solid var(--color-fg); outline-offset: 2px; }
#ov-kpis { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
@media (min-width: 900px) { #ov-kpis { grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 16px; } }
@media (max-width: 520px) {
  #ov-kpis .ui-card { padding: 14px; }
  #ov-kpis .ui-card-label, #ov-kpis .ui-card-sub { font-size: 13px; }
  #ov-kpis .ui-card-value { font-size: 26px; white-space: normal; }
  .ui-tab { padding: 10px 9px; font-size: 15px; }
}
@media print { .ui-tabs, .ui-open { display: none; } .ui-tabpanel { break-before: page; } .ui-tabpanel#overview { break-before: auto; } }
</style>
"""

HEAD = """<meta name="dash-one-writer">
<meta name="dash-form" content="dashboard">
"""

TOP = """<div class="ui ui-monitor">
  <header class="ui-top-bar" id="monitor-head">
    <div>
      <h1 class="ui-title">Монитор финансовой системы Узбекистана</h1>
      <p class="ui-sub">Инфляция, банки и денежно-кредитная политика по открытым данным ЦБ Республики Узбекистан</p>
    </div>
  </header>
  <nav class="ui-tabs" role="tablist" aria-label="Разделы">
    <button class="ui-tab is-active" id="tab-btn-overview" type="button" role="tab" data-tab="overview" aria-selected="true" aria-controls="overview">Обзор</button>
    <button class="ui-tab" id="tab-btn-inflation" type="button" role="tab" data-tab="inflation" aria-selected="false" aria-controls="inflation" tabindex="-1">Инфляция</button>
    <button class="ui-tab" id="tab-btn-banks" type="button" role="tab" data-tab="banks" aria-selected="false" aria-controls="banks" tabindex="-1">Банки</button>
    <button class="ui-tab" id="tab-btn-rates" type="button" role="tab" data-tab="rates" aria-selected="false" aria-controls="rates" tabindex="-1">Ставка ЦБ</button>
  </nav>
"""


def split_template(text: str) -> tuple[list[str], str, str]:
    styles = re.findall(r"<style>.*?</style>", text, re.S)
    body_start = text.index('<div class="ui">') + len('<div class="ui">')
    script_start = text.rindex("<script>")
    body_end = text.rindex("</div>", 0, script_start)
    script = text[script_start + len("<script>"):text.rindex("</script>")]
    return styles, text[body_start:body_end], script


def transform(tab: str, prefix: str, body: str, script: str) -> tuple[str, str]:
    body, n = re.subn(r'<header class="ui-top-bar" id="overview">\s*<h1 class="ui-title">(.*?)</h1>',
                      r'<header class="ui-tab-head" id="\g<0>">', body, count=1, flags=re.S)
    # rebuild the header cleanly (the substitution above only proves the pattern exists)
    body = re.sub(r'<header class="ui-tab-head" id="<header class="ui-top-bar" id="overview">\s*<h1 class="ui-title">(.*?)</h1>">',
                  lambda m: f'<header class="ui-tab-head" id="{prefix}-head">\n    <h2 class="ui-tab-title">{m.group(1)}</h2>', body, flags=re.S)
    assert n == 1, f"{tab}: header not found"
    for old, new in [('data-draw="meta-month"', f'data-draw="{prefix}-meta-month"'), ('id="kpis"', f'id="{prefix}-kpis"'),
                     ('id="method"', f'id="{prefix}-method"')]:
        assert old in body, f"{tab}: {old} missing"
        body = body.replace(old, new)
    script = script.replace('text("meta-month"', f'text("{prefix}-meta-month"')
    script = script.replace('"#kpis ', f'"#{prefix}-kpis ')
    script = script.replace('document.querySelectorAll("[data-swatch]")', f'document.querySelectorAll("#{tab} [data-swatch]")')
    script = script.replace("__HELPERS__", HELPERS)
    assert "__" not in re.sub(r"__delete__", "", script), f"{tab}: placeholder left in script"
    section = f'  <section class="ui-tabpanel" id="{tab}" role="tabpanel" aria-labelledby="tab-btn-{tab}" hidden>{body}  </section>\n'
    return section, script


def main() -> None:
    css_blocks = [PRO_CSS]
    sections, scripts = [], []
    for tab, prefix, path in PAGES:
        styles, body, script = split_template(path.read_text(encoding="utf-8"))
        # the bank template carries the shared CSS itself; the others reference it by placeholder
        css_blocks += [s for s in styles if s.strip() != PRO_CSS.strip()]
        section, script = transform(tab, prefix, body, script)
        sections.append(section)
        scripts.append(script)
    overview = (HERE / "overview.html").read_text(encoding="utf-8")
    overview_js = (HERE / "overview.js").read_text(encoding="utf-8").replace("__HELPERS__", HELPERS)
    html = HEAD + "\n".join(css_blocks) + MONITOR_CSS + TOP + overview + "".join(sections) + "</div>\n"
    html += "".join(f"\n<script>{s}</script>\n" for s in scripts + [overview_js])
    ids = re.findall(r'\bid="([^"]+)"', html)
    dupes = sorted({i for i in ids if ids.count(i) > 1})
    draws = re.findall(r'data-draw="([^"]+)"', html)
    assert not dupes, f"duplicate ids: {dupes}"
    out = HERE / "index.html"
    out.write_text(html, encoding="utf-8")
    print(f"saved {out.name}: {len(html) // 1024} KB, {len(draws)} drawings, {len(set(ids))} ids")


if __name__ == "__main__":
    main()

"""Build the dark glass dashboard: insert the shared helpers into the template.

Usage:  python portfolio/dashboard-glass/build.py <helpers.txt>
Writes portfolio/dashboard-glass/index.html
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
html = (HERE / "index.template.html").read_text(encoding="utf-8")
html = html.replace("__HELPERS__", Path(sys.argv[1]).read_text(encoding="utf-8"))
assert "__HELPERS__" not in html
ids = re.findall(r'\bid="([^"]+)"', html)
dupes = sorted({i for i in ids if ids.count(i) > 1})
assert not dupes, f"duplicate ids: {dupes}"
(HERE / "index.html").write_text(html, encoding="utf-8")
print(f"saved index.html: {len(html) // 1024} KB, {len(re.findall(r'data-draw=', html))} drawings")

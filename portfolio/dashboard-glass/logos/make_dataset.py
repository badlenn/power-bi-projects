"""Write bank_logos.dataset.json for the dashboard: one row per bank with its logo as a data URI.

python make_dataset.py   (reads bank_logos.json from process.py, sources.txt and the bank names in risk_ranking.json)
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
logos = json.loads((HERE / "bank_logos.json").read_text(encoding="utf-8"))
urls = dict(line.split(" ", 1) for line in (HERE / "sources.txt").read_text().split("\n") if line.strip())
names = {r["bank_id"]: r["bank"] for r in json.loads((ROOT / "uz-bank-early-warning/results/dashboard/risk_ranking.json").read_text(encoding="utf-8"))["rows"]}
rows = [{"bank_id": k, "bank": names.get(k, k), "logo": v["uri"], "bg": v["bg"], "source": urls[k].strip()} for k, v in sorted(logos.items())]
meta = [
    {"label": "Источник", "value": "Логотипы банков со страницы ЦБ «Головные офисы банков»: https://cbu.uz/ru/credit-organizations/banks/head-offices/"},
    {"label": "process.py", "value": (HERE / "process.py").read_text(encoding="utf-8")},
]
out = HERE / "bank_logos.dataset.json"
out.write_text(json.dumps({"rows": rows, "meta": meta}, ensure_ascii=False), encoding="utf-8")
print(f"{len(rows)} rows, {out.stat().st_size // 1024} KB")

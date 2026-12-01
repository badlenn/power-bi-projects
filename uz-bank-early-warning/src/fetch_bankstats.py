"""Download bank-by-bank monthly reports from cbu.uz (section "Банковская статистика").

Reports collected (one per month each):
  npl   - Информация о проблемных кредитах коммерческих банков (NPL)
  main  - Сведения об основных показателях коммерческих банков (assets, loans, capital, deposits)
  ld    - Сведения о кредитах и депозитах коммерческих банков (by borrower / depositor type)

Usage:  python src/fetch_bankstats.py
Writes data/raw/<kind>/<report_id>.<ext> and data/raw/reports_index.csv.
"""
from __future__ import annotations

import csv
import datetime as dt
import html
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
BASE = "https://cbu.uz"
LIST = BASE + ("/ru/statistics/bankstats/?arFilter_DATE_ACTIVE_FROM_1=&arFilter_DATE_ACTIVE_FROM_2="
               "&arFilter_ff%5BSECTION_ID%5D=3490&year={y}&month={m}&set_filter=Y")
HEADERS = {"User-Agent": "uz-bank-early-warning (research project)"}
KINDS = {
    "npl": re.compile(r"проблемн\w* кредит\w* коммерческ", re.I),
    "main": re.compile(r"основных показателях коммерческих банков", re.I),
    "ld": re.compile(r"кредитах и депозитах коммерческих банков", re.I),
}


def get(url: str, retries: int = 4) -> requests.Response:
    for attempt in range(retries):
        try:
            r = requests.get(url, headers=HEADERS, timeout=90)
            r.raise_for_status()
            return r
        except requests.RequestException:
            if attempt == retries - 1:
                raise
            time.sleep(2 ** attempt)
    raise RuntimeError("unreachable")


def clean(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def list_month(ym: tuple[int, int]) -> list[dict]:
    y, m = ym
    page = get(LIST.format(y=y, m=m)).text
    out, seen = [], set()
    for rid, title in re.findall(r'href="/ru/statistics/bankstats/(\d+)/"[^>]*>(.*?)</a>', page, re.S):
        title = clean(title)
        if rid in seen or not title:
            continue
        seen.add(rid)
        for kind, pattern in KINDS.items():
            if pattern.search(title):
                # skip regional / sector breakdowns that share words with the patterns
                if kind == "ld" and "регион" in title.lower():
                    continue
                out.append({"kind": kind, "report_id": rid, "title": title, "list_year": y, "list_month": m})
    return out


def download(rec: dict) -> dict:
    folder = RAW / rec["kind"]
    folder.mkdir(parents=True, exist_ok=True)
    existing = list(folder.glob(f"{rec['report_id']}.*"))
    if existing:
        rec["file"] = existing[0].name
        return rec
    page = get(f"{BASE}/ru/statistics/bankstats/{rec['report_id']}/").text
    files = re.findall(r'href="(/upload/[^"]+\.(?:xlsx|xls))"', page, re.I)
    if files:
        ext = files[0].rsplit(".", 1)[1].lower()
        (folder / f"{rec['report_id']}.{ext}").write_bytes(get(BASE + files[0]).content)
        rec["file"] = f"{rec['report_id']}.{ext}"
        rec["source_url"] = BASE + files[0]
    else:
        body = re.search(r'<article class="mainart">(.*?)</article>', page, re.S)
        if body and "<table" in body.group(1):
            (folder / f"{rec['report_id']}.html").write_text(body.group(1), encoding="utf-8")
            rec["file"] = f"{rec['report_id']}.html"
        else:
            rec["file"] = ""
    rec.setdefault("source_url", f"{BASE}/ru/statistics/bankstats/{rec['report_id']}/")
    return rec


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    today = dt.date.today()
    months = [(y, m) for y in range(2018, today.year + 1) for m in range(1, 13) if (y, m) <= (today.year, today.month)]
    with ThreadPoolExecutor(max_workers=4) as pool:
        listed = [rec for chunk in pool.map(list_month, months) for rec in chunk]
    unique = {rec["report_id"]: rec for rec in listed}
    print(f"found {len(unique)} reports: " + ", ".join(f"{k}={sum(r['kind'] == k for r in unique.values())}" for k in KINDS))
    with ThreadPoolExecutor(max_workers=4) as pool:
        recs = list(pool.map(download, unique.values()))
    recs.sort(key=lambda r: (r["kind"], int(r["report_id"])))
    with (RAW / "reports_index.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["kind", "report_id", "title", "list_year", "list_month", "file", "source_url"])
        w.writeheader()
        w.writerows(recs)
    print(f"downloaded; files missing for {sum(not r['file'] for r in recs)} reports")


if __name__ == "__main__":
    main()

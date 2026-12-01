"""Download raw open data from the Central Bank of Uzbekistan (cbu.uz).

Excel links on cbu.uz contain a hash that changes on every update, so the
script reads each source page and picks the current link by file-name pattern.

Usage:  python src/fetch_data.py
"""
from __future__ import annotations

import csv
import datetime as dt
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
BASE = "https://cbu.uz"
HEADERS = {"User-Agent": "uz-inflation-forecast (research project)"}

# page on cbu.uz -> (regex for the xlsx file name, local file name)
EXCEL_SOURCES = {
    "/ru/monetary-policy/annual-inflation/indicators/": (r"inflyatsiya-ko_rsatkichlari\.xlsx", "cpi_headline_core.xlsx"),
    "/ru/monetary-policy/annual-inflation/types/": (r"Bazaviy-inflyatsiya.*\.xlsx", "cpi_core_measures.xlsx"),
    "/ru/monetary-policy/inflationary-expectations/": (r"inflyatsion-kutilmalari\.xlsx", "inflation_expectations.xlsx"),
    "/ru/monetary-policy/refinancing-rate/": (r"asosiy_stavka\.xlsx", "policy_rate.xlsx"),
}

FX_CURRENCIES = ("USD", "RUB", "EUR", "CNY", "KZT")
FX_START = dt.date(2015, 1, 7)  # a Wednesday; rates are sampled weekly


def get(url: str, retries: int = 4) -> requests.Response:
    for attempt in range(retries):
        try:
            r = requests.get(url, headers=HEADERS, timeout=60)
            r.raise_for_status()
            return r
        except requests.RequestException:
            if attempt == retries - 1:
                raise
            time.sleep(2 ** attempt)
    raise RuntimeError("unreachable")


def fetch_excel() -> None:
    for page, (pattern, local) in EXCEL_SOURCES.items():
        html = get(BASE + page).text
        links = re.findall(r'"(/upload/[^"]+\.xlsx)"', html)
        match = [link for link in links if re.search(pattern, link)]
        if not match:
            raise RuntimeError(f"No xlsx matching {pattern!r} on {page}")
        (RAW / local).write_bytes(get(BASE + match[0]).content)
        print(f"saved {local:28s} <- {match[0]}")


def _fx_for_date(day: dt.date) -> list[dict]:
    data = get(f"{BASE}/ru/arkhiv-kursov-valyut/json/all/{day:%Y-%m-%d}/").json()
    out = []
    for row in data:
        if row["Ccy"] in FX_CURRENCIES:
            out.append({
                "request_date": day.isoformat(),
                "rate_date": dt.datetime.strptime(row["Date"], "%d.%m.%Y").date().isoformat(),
                "ccy": row["Ccy"],
                # official rate is quoted per `Nominal` units of currency
                "uzs_per_unit": float(row["Rate"]) / float(row["Nominal"]),
            })
    return out


def fetch_fx(workers: int = 4) -> None:
    """Weekly (Wednesday) official CBU rates; incremental, keeps earlier rows."""
    path = RAW / "fx_weekly.csv"
    rows: list[dict] = []
    done: set[str] = set()
    if path.exists():
        with path.open(newline="") as f:
            rows = list(csv.DictReader(f))
        done = {r["request_date"] for r in rows}

    days, day = [], FX_START
    while day <= dt.date.today():
        if day.isoformat() not in done:
            days.append(day)
        day += dt.timedelta(days=7)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for chunk in pool.map(_fx_for_date, days):
            rows.extend(chunk)

    rows.sort(key=lambda r: (r["request_date"], r["ccy"]))
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["request_date", "rate_date", "ccy", "uzs_per_unit"])
        writer.writeheader()
        writer.writerows(rows)
    print(f"saved fx_weekly.csv: {len(days)} new dates, {len(rows)} rows total")


if __name__ == "__main__":
    RAW.mkdir(parents=True, exist_ok=True)
    fetch_excel()
    fetch_fx()

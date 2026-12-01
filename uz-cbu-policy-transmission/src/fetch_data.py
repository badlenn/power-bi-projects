"""Download data for the policy-transmission project from cbu.uz.

  - UZONIA, daily (Excel export of the CBU list)          -> data/raw/uzonia.csv
  - market lending and deposit rates in UZS, monthly       -> data/raw/{loan,deposit}_rates.xlsx
  - policy rate history                                    -> data/raw/policy_rate.xlsx
  - press releases on policy-rate decisions since 2020     -> data/raw/press/<id>.txt, press_index.csv

Usage:  python src/fetch_data.py
"""
from __future__ import annotations

import csv
import html
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
BASE = "https://cbu.uz"
HEADERS = {"User-Agent": "uz-cbu-policy-transmission (research project)"}
DECISION = re.compile(r"(основн\w* ставк)", re.I)
NOT_DECISION = re.compile(r"(пресс-конференц|о введении основной ставки|основные направления|концептуальн|операционн\w* цел)", re.I)
ARCHIVES = {  # section -> list URL pattern and number of pages to scan
    "monetary-policy/publications/press-releases": ("/ru/monetary-policy/publications/press-releases/?PAGEN_1={n}", 6),
    "press_center/releases": ("/ru/press_center/releases/?PAGEN_1={n}", 33),
    "press_center/news": ("/ru/press_center/news/?PAGEN_1={n}", 139),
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


def find_link(page: str, pattern: str) -> str:
    links = [l for l in re.findall(r'"(/upload/[^"]+\.xlsx)"', get(BASE + page).text) if re.search(pattern, l)]
    if not links:
        raise RuntimeError(f"no file matching {pattern} on {page}")
    return BASE + links[0]


def fetch_uzonia() -> None:
    t = get(BASE + "/ru/monetary-policy/money-market-operations/uzonia/?mode=excel&list_id=874&ncc=y").text
    rows = [[clean(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)] for r in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S)]
    header, body = rows[0], [r for r in rows[1:] if r and re.match(r"\d{2}\.\d{2}\.\d{4}", r[0])]
    with (RAW / "uzonia.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["date", "uzonia", "uzonia_7d", "uzonia_30d", "uzonia_90d", "uzonia_180d", "uzonia_index"])
        for r in body:
            d, m, y = r[0].split(".")
            w.writerow([f"{y}-{m}-{d}"] + r[1:7])
    print(f"uzonia.csv: {len(body)} days (header: {header[:3]}...)")


def fetch_rates() -> None:
    listing = get(BASE + "/ru/statistics/dks/").text
    pages = dict()
    for rid, title in re.findall(r'href="/ru/statistics/dks/(\d+)/"[^>]*>(.*?)</a>', listing, re.S):
        title = clean(title)
        for key, pat in (("loan", "по кредитам в национальной"), ("deposit", "по депозитам в национальной")):
            if pat in title and key not in pages:
                pages[key] = f"/ru/statistics/dks/{rid}/"
    for key, page in pages.items():
        url = find_link(page, r"\.xlsx$")
        (RAW / f"{key}_rates.xlsx").write_bytes(get(url).content)
        print(f"{key}_rates.xlsx <- {url}")
    url = find_link("/ru/monetary-policy/refinancing-rate/", r"asosiy_stavka")
    (RAW / "policy_rate.xlsx").write_bytes(get(url).content)
    print(f"policy_rate.xlsx <- {url}")


def scan(section: str, n: int) -> list[tuple[str, str, str]]:
    pattern, _ = ARCHIVES[section]
    t = get(BASE + pattern.format(n=n)).text
    out = []
    for rid, title in re.findall(rf'href="/ru/{section}/(\d+)/"[^>]*>(.*?)</a>', t, re.S):
        title = clean(title)
        if title and DECISION.search(title) and not NOT_DECISION.search(title):
            out.append((section, rid, title))
    return out


def body_text(page: str) -> str:
    for pat in (r'<article class="mainart">(.*?)</article>', r'itemprop="articleBody">(.*?)(?:<h3>Поделиться|<div class="social)'):
        m = re.search(pat, page, re.S)
        if m:
            part = re.sub(r"<script.*?</script>|<style.*?</style>", " ", m.group(1), flags=re.S)
            part = re.sub(r"<br\s*/?>|</p>|</li>", "\n", part)
            lines = [re.sub(r"[ \t\xa0]+", " ", l).strip() for l in html.unescape(re.sub(r"<[^>]+>", " ", part)).splitlines()]
            return "\n".join(l for l in lines if l)
    return ""


def download(item: tuple[str, str, str]) -> dict:
    section, rid, title = item
    path = RAW / "press" / f"{rid}.txt"
    url = f"{BASE}/ru/{section}/{rid}/"
    if not path.exists():
        page = get(url).text
        date = re.search(r'itemprop="datePublished" content="([\d-]+)"', page) or re.search(r'itemprop="dateModified" content="([\d-]+)"', page)
        path.write_text(f"URL: {url}\nPUBLISHED: {date.group(1) if date else ''}\nTITLE: {title}\n\n{body_text(page)}\n", encoding="utf-8")
    head = path.read_text(encoding="utf-8").split("\n", 3)
    return {"id": rid, "section": section, "published": head[1].removeprefix("PUBLISHED: "), "title": title, "url": url}


def fetch_press() -> None:
    jobs = [(s, n) for s, (_, pages) in ARCHIVES.items() for n in range(1, pages + 1)]
    with ThreadPoolExecutor(max_workers=4) as pool:
        found = [x for chunk in pool.map(lambda j: scan(*j), jobs) for x in chunk]
    unique = {}
    for section, rid, title in found:
        # the same decision can be posted in several sections; keep one per title prefix
        key = re.sub(r"\W+", " ", title.lower())[:90]
        unique.setdefault(key, (section, rid, title))
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(download, unique.values()))
    rows.sort(key=lambda r: r["published"])
    with (RAW / "press_index.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["id", "section", "published", "title", "url"])
        w.writeheader()
        w.writerows(rows)
    print(f"press releases: {len(rows)} saved")


if __name__ == "__main__":
    (RAW / "press").mkdir(parents=True, exist_ok=True)
    fetch_uzonia()
    fetch_rates()
    fetch_press()

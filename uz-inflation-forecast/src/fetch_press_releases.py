"""Download CBU monetary-policy press releases (Russian) as plain text.

Saves data/raw/press_releases/<id>.txt and an index CSV with date, title, url.
Usage:  python src/fetch_press_releases.py
"""
from __future__ import annotations

import csv
import html
import re
import time

from fetch_data import BASE, RAW, get

LIST_URL = BASE + "/ru/monetary-policy/publications/press-releases/"
OUT_DIR = RAW / "press_releases"


def to_text(page: str) -> str:
    page = re.sub(r"<script.*?</script>|<style.*?</style>", " ", page, flags=re.S)
    # keep only the article body
    body = re.search(r'<article class="mainart">(.*?)</article>', page, re.S)
    page = body.group(1) if body else page
    page = re.sub(r"<br\s*/?>|</p>|</li>", "\n", page)
    text = html.unescape(re.sub(r"<[^>]+>", " ", page))
    lines = [re.sub(r"[ \t\xa0]+", " ", line).strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line)


def list_releases() -> list[tuple[str, str]]:
    found: dict[str, str] = {}
    page = 1
    while True:
        html_page = get(f"{LIST_URL}?PAGEN_1={page}").text
        links = re.findall(r'href="(/ru/monetary-policy/publications/press-releases/(\d+)/)"[^>]*>(.*?)</a>', html_page, re.S)
        new = 0
        for _, rid, title in links:
            title = re.sub(r"<[^>]+>|\s+", " ", html.unescape(title)).strip()
            if rid not in found and title:
                found[rid] = title
                new += 1
        if new == 0:
            break
        page += 1
        time.sleep(0.5)
    return list(found.items())


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rows = []
    for rid, title in list_releases():
        path = OUT_DIR / f"{rid}.txt"
        url = f"{LIST_URL}{rid}/"
        if not path.exists():
            page = get(url).text
            # publication timestamp shown as "Дата обновления: 4 ноя 2026, 15:02"
            date = re.search(r"start_frame_cache_pc-pdus'-->([^<]+)<", page)
            text = to_text(page)
            path.write_text(f"URL: {url}\nDATE: {date.group(1).strip() if date else ''}\nTITLE: {title}\n\n{text}\n", encoding="utf-8")
            time.sleep(0.3)
        header = path.read_text(encoding="utf-8").split("\n", 3)
        rows.append({"id": rid, "date": header[1].removeprefix("DATE: "), "title": title, "url": url})
    with (RAW / "press_releases_index.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["id", "date", "title", "url"])
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} press releases saved to {OUT_DIR.relative_to(RAW.parent.parent)}")


if __name__ == "__main__":
    main()

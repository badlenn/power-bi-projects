"""Parse downloaded CBU bank reports into long tables (one row per bank and date).

Usage:  python src/parse_reports.py   -> data/processed/{npl,main,ld}_raw.csv
"""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed"

RU_MONTHS = {"январ": 1, "феврал": 2, "март": 3, "апрел": 4, "ма": 5, "июн": 6, "июл": 7, "август": 8,
             "сентябр": 9, "октябр": 10, "ноябр": 11, "декабр": 12}
UZ_MONTHS = {"январ": 1, "феврал": 2, "март": 3, "апрел": 4, "май": 5, "июн": 6, "июл": 7, "август": 8,
             "сентябр": 9, "октябр": 10, "ноябр": 11, "декабр": 12}
COLUMNS = {
    "npl": ["loans", "npl", "npl_share"],
    "main": ["assets", "assets_share", "loans", "loans_share", "capital", "capital_share", "deposits", "deposits_share"],
    "ld": ["loans", "loans_individuals", "loans_legal", "deposits", "deposits_individuals", "deposits_legal"],
}


def month_no(word: str, table: dict) -> int | None:
    word = word.lower()
    # longest stem first so that "март" is not taken for "ма(й)"
    for stem in sorted(table, key=len, reverse=True):
        if word.startswith(stem):
            return table[stem]
    return None


def as_of_date(title: str) -> pd.Timestamp | None:
    m = re.search(r"на\s+(\d{1,2})\s+([А-Яа-яё]+)\s+(\d{4})", title)
    if m and (mo := month_no(m.group(2), RU_MONTHS)):
        return pd.Timestamp(int(m.group(3)), mo, int(m.group(1)))
    m = re.search(r"(\d{4})\s+йил\s+(\d{1,2})\s+([А-Яа-яЎўҚқҒғҲҳ]+)", title)  # Uzbek: "2022 йил 1 ноябрь"
    if m and (mo := month_no(m.group(3), UZ_MONTHS)):
        return pd.Timestamp(int(m.group(1)), mo, int(m.group(2)))
    return None


def parse_file(kind: str, path: Path) -> pd.DataFrame:
    sheet = pd.read_excel(path, header=None, sheet_name=0)
    title = " ".join(str(v) for v in sheet.iloc[:3].values.ravel() if isinstance(v, str))
    date = as_of_date(title)
    if date is None:
        return pd.DataFrame()
    cols = COLUMNS[kind]
    rows = []
    state = None  # ownership group: banks are listed under "Банки с гос. долей" / "Другие банки"
    for rec in sheet.itertuples(index=False):
        first, name = rec[0], rec[1]
        label = first if isinstance(first, str) else None
        if label:
            low = label.strip().lower()
            if low.startswith("банки с"):
                state = True
            elif low.startswith("другие банки"):
                state = False
        is_bank = isinstance(first, (int, float)) and not pd.isna(first) and isinstance(name, str)
        is_total = label is not None and label.strip().lower().startswith(("всего", "жами"))
        if not (is_bank or is_total):
            continue
        values = list(rec[2:2 + len(cols)])
        if not all(isinstance(v, (int, float)) and not pd.isna(v) for v in values[:1]):
            continue
        rows.append({"date": date, "bank_raw": name.strip() if is_bank else "ВСЕГО", "report": path.stem,
                     "state_owned": state if is_bank else None,
                     **{c: pd.to_numeric(v, errors="coerce") for c, v in zip(cols, values)}})
    return pd.DataFrame(rows)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for kind in COLUMNS:
        frames = [parse_file(kind, p) for p in sorted((RAW / kind).glob("*.xls*"))]
        df = pd.concat([f for f in frames if not f.empty], ignore_index=True)
        # one report per date: if a month was published twice keep the later upload
        df = df.sort_values(["date", "report"]).drop_duplicates(["date", "bank_raw"], keep="last")
        df.to_csv(OUT / f"{kind}_raw.csv", index=False)
        dates = df["date"].drop_duplicates().sort_values()
        print(f"{kind}: {len(df)} rows, {dates.size} dates {dates.min():%Y-%m} .. {dates.max():%Y-%m}, "
              f"{df.loc[df.bank_raw != 'ВСЕГО', 'bank_raw'].nunique()} bank names, "
              f"files skipped: {sum(f.empty for f in frames)}")


if __name__ == "__main__":
    main()

"""Collect a small held-out benchmark from TDnet: recent earnings releases (決算短信) whose financial
statements also come as inline XBRL, the filer's own machine-readable copy of the same tables.

  python benchmark/collect.py DATA_DIR [--days 31] [--seed 20261022]

Lists every 決算短信 with an XBRL zip on TDnet's daily lists (TDnet keeps about a month), draws a
fixed-seed sample per stratum, downloads each PDF and XBRL zip into DATA_DIR/{pdf,xbrl}/, and writes
benchmark/manifest.json: what was drawn, from where, with SHA-256 hashes. The PDFs stay out of the
repository; the manifest identifies every document so it can be fetched again.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import random
import re
import time
import unicodedata
import urllib.error
import urllib.request
from pathlib import Path

BASE = "https://www.release.tdnet.info/inbs/"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) bs-parser-benchmark/0.1"}
STRATA = {"jp_consolidated": 20, "jp_non_consolidated": 5, "ifrs_consolidated": 5}
HERE = Path(__file__).resolve().parent


def get(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=60) as r:
        return r.read()


def cell(row: str, cls: str) -> str:
    m = re.search(rf'(?is)<td[^>]*class="[^"]*\b{cls}\b[^"]*"[^>]*>(.*?)</td>', row)
    return m[1] if m else ""


def day_rows(day: datetime.date) -> list[dict]:
    rows, page, last = [], 1, 1
    while page <= last:
        try:
            html = get(f"{BASE}I_list_{page:03d}_{day:%Y%m%d}.html").decode("utf-8", "replace")
        except urllib.error.HTTPError:
            break                                    # no list for this day (weekend, holiday, too old)
        last = max([last] + [int(p) for p in re.findall(rf"I_list_(\d{{3}})_{day:%Y%m%d}\.html", html)])
        for tr in re.findall(r"(?is)<tr[^>]*>.*?</tr>", html):
            title, xbrl = cell(tr, "kjTitle"), cell(tr, "kjXbrl")
            pdf, zip_ = re.search(r'href="([^"]+\.pdf)"', title), re.search(r'href="([^"]+\.zip)"', xbrl)
            if pdf and zip_:
                rows.append({"date": f"{day:%Y-%m-%d}", "time": re.sub(r"<[^>]+>|\s", "", cell(tr, "kjTime")),
                             "code": re.sub(r"<[^>]+>|\s", "", cell(tr, "kjCode")),
                             "company": re.sub(r"<[^>]+>", "", cell(tr, "kjName")).strip(),
                             "title": re.sub(r"<[^>]+>", "", title).strip(), "pdf": pdf[1], "xbrl": zip_[1]})
        page += 1
        time.sleep(0.5)                              # be polite to the exchange's server
    return rows


def stratum(title: str) -> str | None:
    t = unicodedata.normalize("NFKC", title)
    if "決算短信" not in t or "訂正" in t or "REIT" in t:
        return None
    if "〔日本基準〕" in t or "[日本基準]" in t:
        return "jp_non_consolidated" if "(非連結)" in t else "jp_consolidated"
    if "IFRS" in t and "(連結)" in t:
        return "ifrs_consolidated"
    return None                                      # US GAAP and anything unclear are left out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("data_dir")
    ap.add_argument("--days", type=int, default=31)
    ap.add_argument("--seed", type=int, default=20261022)
    ap.add_argument("--until", default=datetime.date.today().isoformat())
    args = ap.parse_args()
    until = datetime.date.fromisoformat(args.until)
    found = {}
    for k in range(args.days):
        for r in day_rows(until - datetime.timedelta(days=k)):
            if (s := stratum(r["title"])) is not None:
                found[r["pdf"]] = {**r, "stratum": s}  # a release can be listed twice; keep one
    rng = random.Random(args.seed)
    picked = []
    for s, n in STRATA.items():
        pool = sorted((r for r in found.values() if r["stratum"] == s), key=lambda r: r["pdf"])
        picked += rng.sample(pool, min(n, len(pool)))
    data = Path(args.data_dir)
    (data / "pdf").mkdir(parents=True, exist_ok=True)
    (data / "xbrl").mkdir(parents=True, exist_ok=True)
    for r in picked:
        r["doc"] = re.sub(r"^\d{4}|\.pdf$", "", r["pdf"])  # 1401 + date + serial -> date + serial
        for kind, name in (("pdf", r["pdf"]), ("xbrl", r["xbrl"])):
            blob = get(BASE + name)
            (data / kind / f"{r['doc']}{Path(name).suffix}").write_bytes(blob)
            r[f"{kind}_sha256"] = hashlib.sha256(blob).hexdigest()
            time.sleep(0.5)
    manifest = {"source": BASE, "listed_until": args.until, "days": args.days, "seed": args.seed,
                "candidates": {s: sum(r["stratum"] == s for r in found.values()) for s in STRATA},
                "documents": picked}
    (HERE / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(manifest["candidates"]), "->", len(picked), "documents")


if __name__ == "__main__":
    main()

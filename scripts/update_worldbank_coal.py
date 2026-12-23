#!/usr/bin/env python3
"""Update the Australian coal monthly price series from the official World Bank Pink Sheet."""
from __future__ import annotations
import argparse, json, os, re, sys, tempfile, urllib.request
from datetime import datetime
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path
from urllib.parse import urljoin, urlparse
from zoneinfo import ZoneInfo
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
DATA_FILE = ROOT / "data" / "pasar.json"
PAGE_URL = "https://www.worldbank.org/en/research/commodity-markets?language=en"
UA = "Indonesia-Coal-Terminal/1.0 (World Bank Pink Sheet data refresh)"
MONTHS_ID = {
    1:"Januari",2:"Februari",3:"Maret",4:"April",5:"Mei",6:"Juni",
    7:"Juli",8:"Agustus",9:"September",10:"Oktober",11:"November",12:"Desember"
}

class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hrefs = []
    def handle_starttag(self, tag, attrs):
        if tag.lower() == "a":
            href = dict(attrs).get("href")
            if href:
                self.hrefs.append(href)

def get_bytes(url):
    req = urllib.request.Request(url, headers={"User-Agent":UA})
    with urllib.request.urlopen(req, timeout=60) as response:
        if response.status != 200:
            raise RuntimeError(f"HTTP {response.status} for {url}")
        return response.read()

def find_workbook_url():
    html = get_bytes(PAGE_URL).decode("utf-8", errors="replace")
    parser = Links()
    parser.feed(html)
    candidates = [
        urljoin(PAGE_URL, href) for href in parser.hrefs
        if "CMO-Historical-Data-Monthly.xlsx" in href
    ]
    candidates = [u for u in candidates if urlparse(u).hostname == "thedocs.worldbank.org"]
    if not candidates:
        raise RuntimeError("Official World Bank Monthly Prices workbook link was not found on the Commodity Markets page")
    return candidates[0]

def parse_period(value):
    if value is None:
        return None
    match = re.fullmatch(r"\s*(\d{4})M(\d{1,2})\s*", str(value))
    if not match:
        return None
    year, month = int(match.group(1)), int(match.group(2))
    if not 1 <= month <= 12:
        return None
    return year, month

def read_monthly_series(workbook_bytes):
    wb = load_workbook(BytesIO(workbook_bytes), read_only=True, data_only=True)
    sheet = next((s for s in wb.sheetnames if s.strip().lower() == "monthly prices"), None)
    if not sheet:
        raise RuntimeError("Worksheet 'Monthly Prices' not found in the World Bank workbook")
    ws = wb[sheet]
    header_row = coal_col = date_col = None
    for row_idx, row in enumerate(ws.iter_rows(min_row=1, max_row=min(ws.max_row, 30), values_only=True), start=1):
        for col_idx, value in enumerate(row):
            label = str(value or "").strip().replace("**", "").strip().lower()
            if label in ("coal, australia", "coal, australian"):
                header_row, coal_col = row_idx, col_idx
            if label in ("date", "month", "period"):
                date_col = col_idx
        if coal_col is not None:
            break
    if header_row is None or coal_col is None:
        raise RuntimeError("Column 'Coal, Australia' not found in Monthly Prices sheet")
    if date_col is None:
        date_col = 0
    series = {}
    for row in ws.iter_rows(min_row=header_row + 1, values_only=True):
        if len(row) <= max(date_col, coal_col):
            continue
        period = parse_period(row[date_col])
        if not period:
            continue
        value = row[coal_col]
        if isinstance(value, (int, float)) and 0 < float(value) < 1000:
            series[period] = round(float(value), 2)
    wb.close()
    if not series:
        raise RuntimeError("No monthly Australian coal observations found in the World Bank workbook")
    return series

def parse_existing_label(label):
    if not isinstance(label, str):
        return None
    match = re.fullmatch(r"([A-Za-z]+)\s+(\d{4})", label.strip())
    if not match:
        return None
    month_name, year = match.group(1).lower(), int(match.group(2))
    month_map = {name.lower():number for number,name in MONTHS_ID.items()}
    month = month_map.get(month_name)
    if month:
        return year, month
    return None

def month_label(period):
    year, month = period
    return f"{MONTHS_ID[month]} {year}"

def write_summary(message):
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(message + "\n")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    old = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    workbook_url = find_workbook_url()
    workbook_bytes = get_bytes(workbook_url)
    source = read_monthly_series(workbook_bytes)
    latest_period = max(source)
    latest_value = source[latest_period]
    existing = old.get("australia", [])
    if not isinstance(existing, list) or not existing:
        raise RuntimeError("Existing Australia coal price series is missing")

    existing_monthly = {}
    non_monthly = []
    for row in existing:
        if not isinstance(row, list) or len(row) < 2:
            raise RuntimeError("Malformed Australia price row")
        period = parse_existing_label(row[0])
        if period:
            existing_monthly[period] = float(row[1])
        else:
            non_monthly.append(row)

    first_period = min(existing_monthly) if existing_monthly else latest_period
    merged = dict(existing_monthly)
    for period, value in source.items():
        if period >= first_period:
            merged[period] = value
    if latest_period not in merged:
        raise RuntimeError("Latest World Bank month could not be added to dashboard series")

    monthly_rows = [[month_label(period), value] for period,value in sorted(merged.items())]
    updated = dict(old)
    updated["australia"] = non_monthly + monthly_rows
    updated["australiaAsOf"] = f"{latest_period[0]:04d}-{latest_period[1]:02d}"
    updated["australiaSource"] = "World Bank Commodity Price Data (The Pink Sheet), Monthly Prices"
    updated["australiaSourcePage"] = PAGE_URL
    updated["australiaSourceUrl"] = workbook_url
    updated["australiaSpecification"] = "Coal, Australia; thermal coal FOB Newcastle, 6,000 kcal/kg; monthly average; nominal US$/metric tonne."
    now = datetime.now(ZoneInfo("Asia/Jakarta"))
    updated["australiaFetchedAt"] = now.isoformat(timespec="minutes")

    changed = (
        updated["australia"] != old.get("australia")
        or updated["australiaAsOf"] != old.get("australiaAsOf")
    )
    print(f"RESULT | latest={updated['australiaAsOf']} | value={latest_value} USD/mt | rows={len(monthly_rows)} | changed={changed}", flush=True)
    print("SOURCE | " + workbook_url, flush=True)
    if args.dry_run:
        print("DRY RUN | pasar.json not written", flush=True)
        write_summary(f"## World Bank Pink Sheet dry run\n\nLatest: {updated['australiaAsOf']} = US${latest_value}/mt. Monthly rows: {len(monthly_rows)}.")
        return
    if not changed:
        print("NO CHANGE | no commit needed", flush=True)
        with open(os.environ.get("GITHUB_OUTPUT","/dev/null"),"a",encoding="utf-8") as f:
            f.write("changed=false\n")
        write_summary(f"## World Bank Pink Sheet\n\nNo change. Latest source period {updated['australiaAsOf']} = US${latest_value}/mt.")
        return

    fd, tmp = tempfile.mkstemp(prefix="pasar-",suffix=".json",dir=DATA_FILE.parent)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as f:
            json.dump(updated,f,ensure_ascii=False,indent=2)
            f.write("\n")
        json.loads(Path(tmp).read_text(encoding="utf-8"))
        Path(tmp).replace(DATA_FILE)
    finally:
        if Path(tmp).exists():
            Path(tmp).unlink()
    with open(os.environ.get("GITHUB_OUTPUT","/dev/null"),"a",encoding="utf-8") as f:
        f.write("changed=true\n")
    write_summary(f"## World Bank Pink Sheet updated\n\nLatest source period {updated['australiaAsOf']} = US${latest_value}/mt. Workbook: {workbook_url}")

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR | {exc}",file=sys.stderr,flush=True)
        write_summary(f"## World Bank Pink Sheet update failed\n\n{exc}\n\npasar.json preserved.")
        sys.exit(1)

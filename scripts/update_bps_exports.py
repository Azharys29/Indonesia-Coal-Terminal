#!/usr/bin/env python3
"""Fetch BPS monthly coal export weight and value series into a validated JSON snapshot."""
from __future__ import annotations
import json, os, re, sys, time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "bps-ekspor.json"
KEY = os.environ.get("INDONESIA_COAL_TERMINAL", "").strip()
BASE = "https://webapi.bps.go.id/v1/api/view"  # Official BPS detail endpoint for tables 2324 and 2323.
TABLES = {
    "weight": {"id": "MjMyNCMy", "table": 2324, "unit": "Ribu ton"},
    "value": {"id": "MjMyMyMy", "table": 2323, "unit": "Juta US$"},
}
MONTHS = {1:"Januari",2:"Februari",3:"Maret",4:"April",5:"Mei",6:"Juni",7:"Juli",8:"Agustus",9:"September",10:"Oktober",11:"November",12:"Desember"}

def fetch_table(kind: str) -> dict:
    meta = TABLES[kind]
    params = {"domain":"0000","model":"tablestatistic","lang":"ind","id":meta["id"],"key":KEY}
    url = BASE + "?" + urlencode(params)
    last_error = None
    for delay in (0, 1, 3, 6):
        if delay:
            time.sleep(delay)
        req = Request(url, headers={"User-Agent":"Indonesia-Coal-Terminal/1.0","Accept":"application/json"})
        try:
            with urlopen(req, timeout=60) as response:
                payload = json.loads(response.read().decode("utf-8-sig"))
            if payload.get("status") != "OK" or payload.get("data-availability") != "available":
                raise RuntimeError(f"BPS table {meta['table']} unavailable: status={payload.get('status')} availability={payload.get('data-availability')}")
            return payload
        except HTTPError as exc:
            detail = exc.read().decode("utf-8","replace")[:300]
            last_error = f"HTTP {exc.code}: {detail}"
            if exc.code not in (429,500,502,503,504):
                break
        except (URLError, TimeoutError, ValueError, RuntimeError) as exc:
            last_error = f"{type(exc).__name__}: {str(exc)[:300]}"
            if isinstance(exc, RuntimeError):
                break
    raise RuntimeError(f"Cannot fetch BPS table {meta['table']}: {last_error}")

def as_number(value):
    if value is None or value == "" or value == "-":
        return None
    if isinstance(value, (int,float)):
        return float(value)
    try:
        return float(str(value).replace(",", "."))
    except ValueError:
        return None

def extract_coal(payload: dict, kind: str) -> tuple[dict, str, str]:
    vars_ = payload.get("var") or []
    years = payload.get("tahun") or []
    months = payload.get("turtahun") or []
    categories = payload.get("vervar") or []
    subvars = payload.get("turvar") or [{"val":"0"}]
    datacontent = payload.get("datacontent") or {}
    if not isinstance(datacontent, dict) or not vars_ or not years or not months:
        raise RuntimeError(f"BPS table {TABLES[kind]['table']} has incomplete data structure")
    coal = next((x for x in categories if str(x.get("label","")).strip().casefold() in ("batu bara","batubara")), None)
    if not coal:
        raise RuntimeError(f"BPS table {TABLES[kind]['table']} does not contain the Batu bara category")
    var_id = vars_[0].get("val")
    if var_id is None:
        raise RuntimeError(f"BPS table {TABLES[kind]['table']} has no variable ID")
    rows = {}
    for year in years:
        try:
            year_num = int(year.get("label"))
        except (TypeError, ValueError):
            continue
        year_id = year.get("val")
        for month in months:
            try:
                month_num = int(month.get("val"))
            except (TypeError, ValueError):
                continue
            if month_num < 1 or month_num > 12:
                continue
            for subvar in subvars:
                key = f"{coal.get('val')}{var_id}{subvar.get('val','')}{year_id}{month.get('val')}"
                if key in datacontent:
                    rows[f"{year_num:04d}-{month_num:02d}"] = as_number(datacontent[key])
    if not rows:
        raise RuntimeError(f"BPS table {TABLES[kind]['table']} contains no monthly coal observations")
    note = str(vars_[0].get("note") or "").strip()
    return rows, str(payload.get("last_update") or ""), note

def main():
    if not KEY:
        raise SystemExit("Secret INDONESIA_COAL_TERMINAL tidak ditemukan.")
    weight, weight_update, weight_note = extract_coal(fetch_table("weight"), "weight")
    time.sleep(1)
    value, value_update, value_note = extract_coal(fetch_table("value"), "value")
    periods = sorted(set(weight) | set(value))
    series = []
    for period in periods:
        y, m = map(int, period.split("-"))
        series.append({
            "period": period,
            "month": f"{MONTHS[m]} {y}",
            "weightThousandTon": weight.get(period),
            "valueMillionUSD": value.get(period),
        })
    common = [x["period"] for x in series if x["weightThousandTon"] is not None and x["valueMillionUSD"] is not None]
    if len(common) < 3:
        raise RuntimeError(f"Only {len(common)} complete monthly observations; refusing to publish")
    payload = {
        "source": "Badan Pusat Statistik (BPS) — WebAPI",
        "sourcePage": "https://www.bps.go.id/id/exim",
        "apiEndpoint": "https://webapi.bps.go.id/v1/api/view",
        "attribution": "Layanan ini menggunakan API Badan Pusat Statistik (BPS).",
        "definition": "Diolah dari dokumen kepabeanan Ditjen Bea dan Cukai (PEB dan PIB).",
        "weightTableId": 2324,
        "valueTableId": 2323,
        "weightUnit": "Ribu ton",
        "valueUnit": "Juta US$",
        "weightLastUpdated": weight_update,
        "valueLastUpdated": value_update,
        "asOf": common[-1],
        "fetchedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "series": series,
        "notes": "Statistik kepabeanan BPS ditampilkan terpisah dari seri produksi/ekspor ESDM. Jangan menjumlahkan atau membandingkan langsung tanpa menyamakan cakupan dan definisi.",
        "sourceNote": weight_note or value_note,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    if OUT.exists():
        try:
            old = json.loads(OUT.read_text(encoding="utf-8"))
            comparable_old = {k:v for k,v in old.items() if k != "fetchedAt"}
            comparable_new = {k:v for k,v in payload.items() if k != "fetchedAt"}
            if comparable_old == comparable_new:
                print(f"UNCHANGED | asOf={payload['asOf']} | months={len(series)} | source data has not changed")
                return
        except (ValueError, TypeError):
            pass
    temp = OUT.with_suffix(".json.tmp")
    temp.write_text(serialized, encoding="utf-8")
    json.loads(temp.read_text(encoding="utf-8"))
    temp.replace(OUT)
    latest = next(x for x in series if x["period"] == payload["asOf"])
    print(f"UPDATED | asOf={payload['asOf']} | months={len(series)} | weight={latest['weightThousandTon']} thousand tonnes | value={latest['valueMillionUSD']} million USD")
    print(f"SOURCE_UPDATED | weight={weight_update} | value={value_update}")

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR | {type(exc).__name__}: {exc}", file=sys.stderr)
        raise

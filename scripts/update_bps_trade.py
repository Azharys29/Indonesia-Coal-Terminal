#!/usr/bin/env python3
"""Fetch BPS coal export detail by destination country and BTKI 8-digit HS code."""
from __future__ import annotations
import json, os, re, sys, time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "bps-destinasi.json"
KEY = os.environ.get("INDONESIA_COAL_TERMINAL", "").strip()
BASE = "https://webapi.bps.go.id/v1/api/dataexim"
YEARS = (2024, 2025, 2026)
CODES = {
    "27011100": "Antrasit",
    "27011210": "Batubara bituminus — coking coal",
    "27011290": "Batubara bituminus — selain coking coal",
    "27011900": "Batubara lainnya (other coal)",
}
MONTHS = {1:"Januari",2:"Februari",3:"Maret",4:"April",5:"Mei",6:"Juni",7:"Juli",8:"Agustus",9:"September",10:"Oktober",11:"November",12:"Desember"}

def number(value, field):
    try:
        result = float(value)
    except (TypeError, ValueError):
        raise RuntimeError(f"Nilai {field} tidak numerik: {value!r}")
    if result < 0:
        raise RuntimeError(f"Nilai {field} negatif: {result}")
    return result

def fetch(year: int, code: str) -> list[dict]:
    url = f"{BASE}/sumber/1/kodehs/{code}/jenishs/2/tahun/{year}/periode/1/key/{quote(KEY, safe='')}/"
    last_error = None
    for delay in (0, 2, 5, 10):
        if delay:
            time.sleep(delay)
        req = Request(url, headers={"User-Agent":"Indonesia-Coal-Terminal/1.0","Accept":"application/json"})
        try:
            with urlopen(req, timeout=60) as response:
                payload = json.loads(response.read().decode("utf-8-sig"))
            if not isinstance(payload, dict) or payload.get("status") != "OK":
                raise RuntimeError(f"BPS status bukan OK untuk {year}/{code}")
            rows = payload.get("data")
            if payload.get("data-availability") != "available" or not isinstance(rows, list) or not rows:
                raise RuntimeError(f"BPS tidak menyediakan data {year}/{code}: {payload.get('data-availability')}")
            return rows
        except HTTPError as exc:
            detail = exc.read().decode("utf-8","replace")[:200]
            last_error = f"HTTP {exc.code}: {detail}"
            if exc.code not in (429,500,502,503,504):
                break
        except (URLError, TimeoutError, ValueError, RuntimeError) as exc:
            last_error = f"{type(exc).__name__}: {str(exc)[:240]}"
            if isinstance(exc, RuntimeError):
                break
    raise RuntimeError(f"Gagal mengambil BPS {year}/{code}: {last_error}")

def main():
    if not KEY:
        raise SystemExit("Secret INDONESIA_COAL_TERMINAL tidak ditemukan.")
    countries = defaultdict(lambda: {"valueUSD":0.0,"netWeightKg":0.0,"records":0})
    monthly = defaultdict(lambda: {"valueUSD":0.0,"netWeightKg":0.0,"records":0})
    hs_totals = defaultdict(lambda: {"valueUSD":0.0,"netWeightKg":0.0,"records":0})
    total_rows = 0
    latest_period = ""
    for year in YEARS:
        for code, label in CODES.items():
            rows = fetch(year, code)
            seen_months = set()
            for row in rows:
                if not isinstance(row, dict):
                    raise RuntimeError(f"Record BPS {year}/{code} bukan object")
                country = str(row.get("ctr") or "").strip()
                if not country:
                    raise RuntimeError(f"Negara tujuan kosong pada {year}/{code}")
                match = re.match(r"\[(\d{2})\]", str(row.get("bulan") or ""))
                if not match:
                    raise RuntimeError(f"Format bulan BPS tidak dikenal: {row.get('bulan')!r}")
                month = int(match.group(1))
                if not 1 <= month <= 12:
                    raise RuntimeError(f"Bulan di luar rentang: {month}")
                hs_text = str(row.get("kodehs") or "")
                if not hs_text.startswith(f"[{code}]"):
                    raise RuntimeError(f"Kode HS respons tidak sesuai query {code}: {hs_text[:100]}")
                value = number(row.get("value"), "value")
                weight = number(row.get("netweight"), "netweight")
                period = f"{year:04d}-{month:02d}"
                latest_period = max(latest_period, period)
                seen_months.add(period)
                for target in (countries[(year,country)], monthly[(year,month,country)], hs_totals[(year,code)]):
                    target["valueUSD"] += value
                    target["netWeightKg"] += weight
                    target["records"] += 1
                total_rows += 1
            if not seen_months:
                raise RuntimeError(f"Tidak ada periode bulanan untuk {year}/{code}")
            print(f"OK | {year} | HS {code} | {len(rows)} records | {len(seen_months)} bulan | {len({str(r.get('ctr','')).strip() for r in rows})} negara")
            time.sleep(1)

    destinations = [
        {"year":y,"country":c,**{k:round(v[k],2) if k != "records" else v[k] for k in ("valueUSD","netWeightKg","records")}}
        for (y,c),v in sorted(countries.items())
    ]
    monthly_destinations = [
        {"period":f"{y:04d}-{m:02d}","month":MONTHS[m],"country":c,**{k:round(v[k],2) if k != "records" else v[k] for k in ("valueUSD","netWeightKg","records")}}
        for (y,m,c),v in sorted(monthly.items())
    ]
    hs_breakdown = [
        {"year":y,"code":code,"description":CODES[code],**{k:round(v[k],2) if k != "records" else v[k] for k in ("valueUSD","netWeightKg","records")}}
        for (y,code),v in sorted(hs_totals.items())
    ]
    totals_by_year = []
    for year in YEARS:
        items = [v for (y,_),v in countries.items() if y == year]
        totals_by_year.append({
            "year":year,
            "valueUSD":round(sum(x["valueUSD"] for x in items),2),
            "netWeightKg":round(sum(x["netWeightKg"] for x in items),2),
            "countries":sum(1 for x in items),
            "records":sum(x["records"] for x in items),
        })
    payload = {
        "source":"Badan Pusat Statistik (BPS) — WebAPI Foreign Trade Data",
        "sourcePage":"https://www.bps.go.id/id/exim",
        "apiEndpoint":BASE,
        "attribution":"Layanan ini menggunakan API Badan Pusat Statistik (BPS).",
        "tradeDirection":"Ekspor",
        "periodType":"Bulanan",
        "hsType":"BTKI 8 digit",
        "hsCodes":[{"code":code,"description":label} for code,label in CODES.items()],
        "years":list(YEARS),
        "asOf":latest_period,
        "fetchedAt":datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "units":{"value":"US$","netWeight":"kg"},
        "definition":"Nilai ekspor dalam US$ dan berat bersih dalam kg, diagregasi dari data BPS menurut negara tujuan, kode HS, pelabuhan keluar, dan bulan transaksi.",
        "coverageNote":"Cakupan inti batubara mencakup empat pos BTKI 8 digit yang berhasil dikembalikan API: 27011100, 27011210, 27011290, dan 27011900. Ini mencakup empat pos utama kelompok HS 2701, tetapi bukan seluruh Bab 27. Pos 27012000 (briket) tidak mengembalikan record pada pengujian API dan tidak diisi nol. Lignit 27021000 diuji terpisah, tetapi tidak dimasukkan karena merupakan kelompok HS 2702 dan tidak termasuk kategori Batu bara pada tabel pembanding BPS 2323/2324. Bulan tanpa record tidak ditampilkan dan tidak diartikan sebagai ekspor nol. Pangsa negara dihitung hanya terhadap empat pos HS 2701 yang tercakup.",
        "totalsByYear":totals_by_year,
        "hsBreakdown":hs_breakdown,
        "destinations":destinations,
        "monthlyDestinations":monthly_destinations,
        "recordCount":total_rows,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    if OUT.exists():
        try:
            old = json.loads(OUT.read_text(encoding="utf-8"))
            if {k:v for k,v in old.items() if k != "fetchedAt"} == {k:v for k,v in payload.items() if k != "fetchedAt"}:
                print(f"UNCHANGED | asOf={latest_period} | records={total_rows}")
                return
        except (ValueError, TypeError):
            pass
    temp = OUT.with_suffix(".json.tmp")
    temp.write_text(serialized, encoding="utf-8")
    json.loads(temp.read_text(encoding="utf-8"))
    temp.replace(OUT)
    print(f"UPDATED | asOf={latest_period} | records={total_rows} | countries={len(destinations)} | monthly destination rows={len(monthly_destinations)}")

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR | {type(exc).__name__}: {exc}", file=sys.stderr)
        raise

#!/usr/bin/env python3
"""Diagnostic-only coverage probe for official BPS coal-related export HS codes."""
from __future__ import annotations
import json, os, time
from urllib.parse import quote
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

KEY = os.environ.get("INDONESIA_COAL_TERMINAL", "").strip()
BASE = "https://webapi.bps.go.id/v1/api/dataexim"
# Core coal and coal-related BTKI 2022 lines cited in the 2026 export-control schedule.
CODES = {
    "27011100": "Antrasit",
    "27011210": "Batubara bituminus — batu bara bahan bakar (deskripsi ketentuan ekspor 2026)",
    "27011290": "Batubara bituminus — lainnya",
    "27011900": "Batubara lainnya",
    "27012000": "Briket dan bahan bakar padat dari batubara",
    "27021000": "Lignit, tidak diaglomerasi",
    "27022000": "Lignit diaglomerasi",
    "27030010": "Gambut, dipadatkan atau tidak, tidak diaglomerasi",
    "27030020": "Gambut diaglomerasi",
}
YEARS = ("2024", "2025", "2026")

def probe(year: str, code: str) -> dict:
    url = f"{BASE}/sumber/1/kodehs/{code}/jenishs/2/tahun/{year}/periode/1/key/{quote(KEY, safe='')}/"
    req = Request(url, headers={"User-Agent":"Indonesia-Coal-Terminal/1.0","Accept":"application/json"})
    try:
        with urlopen(req, timeout=60) as response:
            payload = json.loads(response.read().decode("utf-8-sig"))
        if not isinstance(payload, dict):
            return {"year":year,"hsCode":code,"availability":"unexpected_response","records":0}
        rows = payload.get("data")
        if not isinstance(rows, list):
            rows = []
        countries = sorted({str(row.get("ctr","")).strip() for row in rows if isinstance(row,dict) and row.get("ctr")})
        months = sorted({str(row.get("bulan","")).strip() for row in rows if isinstance(row,dict) and row.get("bulan")})
        codes = sorted({str(row.get("kodehs","")).strip() for row in rows if isinstance(row,dict) and row.get("kodehs")})
        return {
            "year":year,"hsCode":code,"description":CODES[code],
            "status":payload.get("status"),"availability":payload.get("data-availability"),
            "records":len(rows),"countryCount":len(countries),"countries":countries,
            "monthCount":len(months),"months":months,"hsCodeSamples":codes[:3],
            "valueUSD":round(sum(float(r.get("value") or 0) for r in rows if isinstance(r,dict)),2),
            "netWeightKg":round(sum(float(r.get("netweight") or 0) for r in rows if isinstance(r,dict)),2),
        }
    except HTTPError as exc:
        detail=exc.read().decode("utf-8","replace")[:160]
        return {"year":year,"hsCode":code,"description":CODES[code],"availability":f"http_{exc.code}","records":0,"detail":detail}
    except (URLError, TimeoutError, ValueError) as exc:
        return {"year":year,"hsCode":code,"description":CODES[code],"availability":"request_error","records":0,"detail":f"{type(exc).__name__}: {str(exc)[:160]}"}

def main():
    if not KEY:
        raise SystemExit("Secret INDONESIA_COAL_TERMINAL tidak ditemukan.")
    results=[]
    for year in YEARS:
        for code in CODES:
            result=probe(year,code)
            results.append(result)
            print(f"{year} | {code} | {result.get('availability')} | records={result.get('records')} | countries={result.get('countryCount',0)} | months={result.get('monthCount',0)}")
            time.sleep(1)
    report={
        "endpoint":BASE,
        "query":{"sumber":1,"jenishs":2,"periode":1,"years":list(YEARS)},
        "classificationNote":"BTKI 2022 and the 2026 Indonesian export-control schedule; descriptions are operational labels and should be reconciled against the legally effective tariff nomenclature before formal customs use.",
        "results":results,
    }
    print(json.dumps(report,ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()

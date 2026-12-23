#!/usr/bin/env python3
"""Diagnostic-only probe for the official BPS foreign-trade endpoint (no public data write)."""
from __future__ import annotations
import json, os, sys, time
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

KEY = os.environ.get("INDONESIA_COAL_TERMINAL", "").strip()
BASE = "https://webapi.bps.go.id/v1/api/dataexim"

def probe(year: str, hs_code: str, hs_type: str) -> dict:
    # BPS dataexim: export=1, HS full-code classification=2 or chapter=1, monthly=1.
    url = f"{BASE}/sumber/1/kodehs/{hs_code}/jenishs/{hs_type}/tahun/{year}/periode/1/key/{KEY}/"
    req = Request(url, headers={"User-Agent":"Indonesia-Coal-Terminal/1.0","Accept":"application/json"})
    with urlopen(req, timeout=60) as response:
        body = response.read().decode("utf-8-sig")
    payload = json.loads(body)
    if not isinstance(payload, dict):
        raise RuntimeError(f"{year}: unexpected response root")
    if payload.get("status") != "OK":
        raise RuntimeError(f"{year}: BPS status={payload.get('status')}; message={payload.get('message') or payload.get('error') or 'no detail'}")
    rows = payload.get("data")
    if not isinstance(rows, list):
        raise RuntimeError(f"{year}: data field is not a list; availability={payload.get('data-availability')}")
    # Summarize schema and data shape only; never print the API key or full response.
    fields = sorted({k for row in rows if isinstance(row, dict) for k in row})
    countries = sorted({str(row.get("ctr","")).strip() for row in rows if isinstance(row, dict) and row.get("ctr")})
    months = sorted({str(row.get("bulan","")).strip() for row in rows if isinstance(row, dict) and row.get("bulan")})
    codes = sorted({str(row.get("kodehs","")).strip() for row in rows if isinstance(row, dict) and row.get("kodehs")})
    totals = {
        "valueUSD": round(sum(float(r.get("value") or 0) for r in rows if isinstance(r,dict)), 2),
        "netWeightKg": round(sum(float(r.get("netweight") or 0) for r in rows if isinstance(r,dict)), 2),
    }
    return {
        "year": year, "availability": payload.get("data-availability"),
        "records": len(rows), "fields": fields, "countryCount": len(countries),
        "countrySamples": countries[:8], "monthLabels": months[:12],
        "hsCodeSamples": codes[:4], "aggregateCheck": totals,
        "metadataFields": sorted((payload.get("metadata") or {}).keys()) if isinstance(payload.get("metadata"),dict) else [],
    }

def main():
    if not KEY:
        raise SystemExit("Secret INDONESIA_COAL_TERMINAL tidak ditemukan.")
    results = []
    # BTKI 2022 eight-digit coal subheadings; test the reference year with confirmed chapter data.
    cases = [("2024", code, "2") for code in ("27011100","27011210","27011290","27011900","27012000")]
    for year, hs_code, hs_type in cases:
        try:
            result = probe(year, hs_code, hs_type)
            result["hsQuery"] = hs_code
            result["hsType"] = hs_type
            results.append(result)
        except HTTPError as exc:
            detail = exc.read().decode("utf-8","replace")[:240]
            raise RuntimeError(f"BPS dataexim HTTP {exc.code} untuk {year}: {detail}") from exc
        except (URLError, TimeoutError, ValueError) as exc:
            raise RuntimeError(f"BPS dataexim gagal untuk {year}: {type(exc).__name__}: {str(exc)[:240]}") from exc
        time.sleep(1)
    print(json.dumps({"endpoint": BASE, "query": {"sumber":1,"kodehs":"BTKI 2022 coal subheadings (8 digits)","jenishs":"2","periode":1}, "results":results}, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR | {type(exc).__name__}: {exc}", file=sys.stderr)
        raise

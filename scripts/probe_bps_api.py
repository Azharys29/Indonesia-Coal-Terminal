#!/usr/bin/env python3
"""Probe official BPS static-table detail and Excel links; never print API key."""
from __future__ import annotations
import json, os, time
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

BASE = "https://webapi.bps.go.id/v1/api/view"
KEY = os.environ.get("INDONESIA_COAL_TERMINAL", "").strip()
TABLES = {
    "2324": ("MjMyNCMy", "Berat bersih ekspor hasil tambang"),
    "2323": ("MjMyMyMy", "Nilai ekspor hasil tambang"),
}

def request_json(url: str):
    last = None
    for attempt, delay in enumerate((0, 1, 3, 6), 1):
        if delay:
            time.sleep(delay)
        req = Request(url, headers={"User-Agent": "Indonesia-Coal-Terminal/1.0", "Accept": "application/json"})
        try:
            with urlopen(req, timeout=45) as response:
                raw = response.read()
            return json.loads(raw.decode("utf-8-sig"))
        except HTTPError as exc:
            body = exc.read().decode("utf-8", "replace")[:350]
            last = f"HTTP {exc.code}: {body}"
            if exc.code not in (429, 500, 502, 503, 504):
                break
        except (URLError, TimeoutError, ValueError) as exc:
            last = f"{type(exc).__name__}: {str(exc)[:250]}"
    raise RuntimeError(last or "request failed")

def find_excel(value):
    if isinstance(value, dict):
        for k, v in value.items():
            if k.lower() == "excel" and isinstance(v, str):
                return v
            found = find_excel(v)
            if found:
                return found
    elif isinstance(value, list):
        for item in value:
            found = find_excel(item)
            if found:
                return found
    return None

def main():
    if not KEY:
        raise SystemExit("Secret INDONESIA_COAL_TERMINAL tidak ditemukan.")
    failed = False
    for table_id, (encoded_id, label) in TABLES.items():
        params = {"domain": "0000", "model": "tablestatistic", "lang": "ind", "id": encoded_id, "key": KEY}
        url = BASE + "?" + urlencode(params)
        try:
            payload = request_json(url)
            status = payload.get("status")
            print(f"TABLE {table_id} | {label} | api_status={status} | availability={payload.get('data-availability')}")
            print(f"RESPONSE_FIELDS | {','.join(sorted(payload.keys()))}")
            data = payload.get("data")
            if status != "OK" or not data:
                print("FAIL | BPS tidak mengembalikan data detail tabel")
                failed = True
                continue
            excel_url = find_excel(data)
            print(f"DATA_SHAPE | {type(data).__name__} | excel_link={'yes' if excel_url else 'no'}")
            if not excel_url:
                print("FAIL | respons tidak memuat tautan Excel")
                failed = True
                continue
            if excel_url.startswith("//"):
                excel_url = "https:" + excel_url
            if not excel_url.startswith("https://"):
                print("FAIL | tautan unduhan bukan HTTPS")
                failed = True
                continue
            req = Request(excel_url, headers={"User-Agent": "Indonesia-Coal-Terminal/1.0"})
            with urlopen(req, timeout=60) as response:
                content = response.read()
                ctype = response.headers.get("Content-Type", "")
                disposition = response.headers.get("Content-Disposition", "")
            print(f"DOWNLOAD | bytes={len(content)} | content_type={ctype} | disposition={disposition[:120]}")
            if len(content) < 1000:
                print("FAIL | berkas unduhan terlalu kecil")
                failed = True
        except Exception as exc:
            print(f"FAIL | tabel {table_id} | {type(exc).__name__}: {str(exc)[:350]}")
            failed = True
    if failed:
        raise SystemExit(1)
    print("PASS | Kedua tabel BPS berhasil diakses dan berkas unduhannya terverifikasi. Data dashboard belum diubah.")

if __name__ == "__main__":
    main()

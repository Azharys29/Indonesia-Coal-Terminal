#!/usr/bin/env python3
"""Probe BPS WebAPI table metadata and downloadable files without publishing data."""
from __future__ import annotations
import json, os, sys
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

BASE = "https://webapi.bps.go.id/v1/api/view"
KEY = os.environ.get("INDONESIA_COAL_TERMINAL", "").strip()
TABLES = {
    "2324": ("MjMyNCMy", "Berat bersih ekspor hasil tambang"),
    "2323": ("MjMyMyMy", "Nilai ekspor hasil tambang"),
}

def get(url: str, timeout: int = 45):
    req = Request(url, headers={"User-Agent": "Indonesia-Coal-Terminal/1.0"})
    with urlopen(req, timeout=timeout) as response:
        return response.read(), response.headers

def main():
    if not KEY:
        raise SystemExit("Secret INDONESIA_COAL_TERMINAL tidak ditemukan.")
    failed = False
    for table_id, (encoded_id, label) in TABLES.items():
        url = BASE + "?" + urlencode({"model": "tablestatistic", "id": encoded_id, "key": KEY, "lang": "ind"})
        try:
            raw, headers = get(url)
            payload = json.loads(raw.decode("utf-8-sig"))
            status = payload.get("status")
            data = payload.get("data") or {}
            print(f"TABLE {table_id} | {label} | api_status={status} | availability={payload.get('data-availability')}")
            print(f"METADATA | title={data.get('title')} | updated={data.get('updt_date')} | fields={','.join(sorted(data.keys()))}")
            if status != "OK" or not data.get("excel"):
                print("FAIL | metadata tidak menyediakan tautan Excel")
                failed = True
                continue
            excel_url = data["excel"]
            if excel_url.startswith("//"):
                excel_url = "https:" + excel_url
            if not excel_url.startswith("https://"):
                print("FAIL | tautan unduhan bukan HTTPS")
                failed = True
                continue
            content, file_headers = get(excel_url)
            ctype = file_headers.get("Content-Type", "")
            disposition = file_headers.get("Content-Disposition", "")
            print(f"DOWNLOAD | bytes={len(content)} | content_type={ctype} | disposition={disposition[:160]}")
            if len(content) < 1000:
                print("FAIL | berkas unduhan terlalu kecil untuk tabel")
                failed = True
        except (HTTPError, URLError, TimeoutError, ValueError, KeyError) as exc:
            print(f"FAIL | tabel {table_id} | {type(exc).__name__}: {str(exc)[:240]}")
            failed = True
    if failed:
        raise SystemExit(1)
    print("PASS | Kedua endpoint dan berkas unduhan BPS dapat diakses. Belum ada data dashboard yang diubah.")

if __name__ == "__main__":
    main()

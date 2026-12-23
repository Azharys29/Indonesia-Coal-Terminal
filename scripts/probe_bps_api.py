#!/usr/bin/env python3
"""Discover official BPS static-table IDs for coal export tables."""
from __future__ import annotations
import json, os, time
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

BASE = "https://webapi.bps.go.id/v1/api"
KEY = os.environ.get("INDONESIA_COAL_TERMINAL", "").strip()
QUERIES = [
    "Berat Bersih Ekspor Bulanan Hasil Tambang Menurut Komoditas Tidak Termasuk Migas",
    "Nilai Ekspor Bulanan Hasil Tambang Menurut Komoditas Tidak Termasuk Migas",
]

def get_json(url):
    last = None
    for delay in (0, 1, 3):
        if delay:
            time.sleep(delay)
        req = Request(url, headers={"User-Agent":"Indonesia-Coal-Terminal/1.0","Accept":"application/json"})
        try:
            with urlopen(req, timeout=45) as r:
                return json.loads(r.read().decode("utf-8-sig"))
        except HTTPError as e:
            last = f"HTTP {e.code}: {e.read().decode('utf-8','replace')[:250]}"
            if e.code not in (429,500,502,503,504): break
        except Exception as e:
            last = f"{type(e).__name__}: {str(e)[:200]}"
    raise RuntimeError(last or "request failed")

def data_items(payload):
    data=payload.get("data")
    if isinstance(data,list) and len(data)>1 and isinstance(data[1],list):
        return data[1]
    if isinstance(data,list):
        return data
    return []

def main():
    if not KEY: raise SystemExit("Secret INDONESIA_COAL_TERMINAL tidak ditemukan.")
    failed=False
    for q in QUERIES:
        params={"model":"statictable","domain":"0000","lang":"ind","key":KEY,"keyword":q}
        url=BASE+"/list?"+urlencode(params)
        try:
            payload=get_json(url)
            print(f"QUERY | {q[:44]} | status={payload.get('status')} | availability={payload.get('data-availability')}")
            if payload.get("status")!="OK":
                print("ERROR | "+str(payload.get("message",""))[:250]); failed=True; continue
            items=data_items(payload)
            print(f"ITEMS | {len(items)}")
            for item in items:
                if isinstance(item,dict):
                    print("TABLE | "+json.dumps(item,ensure_ascii=False)[:900])
            if not items: failed=True
        except Exception as e:
            print(f"FAIL | {type(e).__name__}: {str(e)[:300]}"); failed=True
    if failed: raise SystemExit(1)
    print("PASS | Daftar tabel statis BPS berhasil diakses; belum ada data dashboard yang diubah.")
if __name__=="__main__": main()

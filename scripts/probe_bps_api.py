#!/usr/bin/env python3
"""Probe BPS static table detail for previously identified table numbers."""
import json, os, time
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError
KEY=os.environ.get("INDONESIA_COAL_TERMINAL","").strip()
URL="https://webapi.bps.go.id/v1/view"
IDS=("2324","2323","1034")

def main():
    if not KEY: raise SystemExit("Secret INDONESIA_COAL_TERMINAL tidak ditemukan.")
    failed=False
    for tid in IDS:
        params={"domain":"0000","model":"statictable","lang":"ind","id":tid,"key":KEY}
        url=URL+"?"+urlencode(params)
        last=None
        for delay in (0,1,3):
            if delay: time.sleep(delay)
            try:
                req=Request(url,headers={"User-Agent":"Indonesia-Coal-Terminal/1.0","Accept":"application/json"})
                with urlopen(req,timeout=45) as r: p=json.loads(r.read().decode("utf-8-sig"))
                break
            except HTTPError as e:
                last=f"HTTP {e.code}: {e.read().decode('utf-8','replace')[:250]}"
        else:
            print(f"FAIL | id={tid} | {last}"); failed=True; continue
        d=p.get("data")
        print(f"DETAIL | id={tid} | status={p.get('status')} | availability={p.get('data-availability')} | fields={','.join(p.keys())}")
        if isinstance(d,dict):
            print("DATA | "+json.dumps({k:v for k,v in d.items() if k not in ("excel",)},ensure_ascii=False)[:1000])
            print("EXCEL | "+("yes" if d.get("excel") else "no"))
        else: print("DATA_SHAPE | "+type(d).__name__)
        if p.get("status")!="OK": failed=True
    if failed: raise SystemExit(1)
if __name__=="__main__": main()

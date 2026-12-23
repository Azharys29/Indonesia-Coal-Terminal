#!/usr/bin/env python3
"""Inspect BPS monthly coal export table data structure using its official API."""
import json, os, time
from urllib.parse import urlencode
from urllib.request import Request, urlopen
KEY=os.environ.get("INDONESIA_COAL_TERMINAL","").strip()
BASE="https://webapi.bps.go.id/v1/api/view"
TABLES={"2324":("MjMyNCMy","Berat bersih ekspor bulanan hasil tambang"),"2323":("MjMyMyMy","Nilai ekspor bulanan hasil tambang")}
def fetch(url):
    for delay in (0,1,3):
        if delay: time.sleep(delay)
        req=Request(url,headers={"User-Agent":"Indonesia-Coal-Terminal/1.0","Accept":"application/json"})
        with urlopen(req,timeout=45) as r: return json.loads(r.read().decode("utf-8-sig"))
    raise RuntimeError("unreachable")
def main():
    if not KEY: raise SystemExit("Secret INDONESIA_COAL_TERMINAL tidak ditemukan.")
    failed=False
    for tid,(encoded,label) in TABLES.items():
        url=BASE+"?"+urlencode({"domain":"0000","model":"tablestatistic","lang":"ind","id":encoded,"key":KEY})
        try:
            p=fetch(url)
            print(f"TABLE | {tid} | {label} | status={p.get('status')} | availability={p.get('data-availability')} | last_update={p.get('last_update')}")
            if p.get("status")!="OK" or p.get("data-availability")!="available":
                print("FAIL | API table data unavailable"); failed=True; continue
            for key in ("metadata","subject","var","turvar","labelvervar","vervar","tahun","turtahun"):
                value=p.get(key)
                if key=="vervar" and isinstance(value,list): value=value[:5]
                print(f"{key.upper()} | "+json.dumps(value,ensure_ascii=False)[:1600])
            dc=p.get("datacontent") or {}
            print(f"DATACONTENT | type={type(dc).__name__} | count={len(dc) if hasattr(dc,'__len__') else 'na'}")
            if isinstance(dc,dict):
                for k,v in list(dc.items())[:18]: print(f"VALUE | {k} | {v}")
            if not dc: failed=True
        except Exception as e:
            print(f"FAIL | {tid} | {type(e).__name__}: {str(e)[:250]}"); failed=True
    if failed: raise SystemExit(1)
    print("PASS | Kedua tabel BPS mengembalikan datacontent melalui API resmi.")
if __name__=="__main__": main()

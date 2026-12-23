#!/usr/bin/env python3
"""Find BPS static tables related to coal exports using the official API."""
import json, os, time
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError

BASE="https://webapi.bps.go.id/v1/api/list"
KEY=os.environ.get("INDONESIA_COAL_TERMINAL","").strip()
TERMS=("batu bara","tambang","hasil tambang","2324")

def get_json(url):
    last=None
    for delay in (0,1,3):
        if delay: time.sleep(delay)
        req=Request(url,headers={"User-Agent":"Indonesia-Coal-Terminal/1.0","Accept":"application/json"})
        try:
            with urlopen(req,timeout=45) as r: return json.loads(r.read().decode("utf-8-sig"))
        except HTTPError as e:
            last=f"HTTP {e.code}: {e.read().decode('utf-8','replace')[:200]}"
            if e.code not in (429,500,502,503,504): break
    raise RuntimeError(last or "request failed")

def main():
    if not KEY: raise SystemExit("Secret INDONESIA_COAL_TERMINAL tidak ditemukan.")
    failed=False
    for term in TERMS:
        params={"model":"statictable","domain":"0000","lang":"ind","key":KEY,"keyword":term,"page":1}
        try:
            p=get_json(BASE+"?"+urlencode(params))
            print(f"SEARCH | {term} | status={p.get('status')} | availability={p.get('data-availability')} | fields={','.join(p.keys())}")
            d=p.get("data")
            if isinstance(d,list) and len(d)>1: items=d[1]
            else: items=[]
            print("ITEMS | "+str(len(items)))
            for item in items or []:
                if isinstance(item,dict):
                    print("TABLE | "+json.dumps(item,ensure_ascii=False)[:1000])
            if p.get("status")!="OK": failed=True
        except Exception as e:
            print(f"FAIL | {term} | {type(e).__name__}: {str(e)[:250]}"); failed=True
    if failed: raise SystemExit(1)
    print("PASS | Endpoint listing BPS merespons. Periksa hasil judul tabel di atas.")
if __name__=="__main__": main()

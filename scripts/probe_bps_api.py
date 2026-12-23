#!/usr/bin/env python3
"""Probe candidate BPS static-table detail routes; credentials are never printed."""
import json, os, time
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError
KEY=os.environ.get("INDONESIA_COAL_TERMINAL","").strip()
BASES=("https://webapi.bps.go.id/v1/api/view","https://webapi.bps.go.id/v1/view")
IDS=("2324","2323","MjMyNCMy","MjMyMyMy")
MODELS=("statictable","tablestatistic")
def main():
    if not KEY: raise SystemExit("Secret INDONESIA_COAL_TERMINAL tidak ditemukan.")
    for base in BASES:
      for model in MODELS:
       for tid in IDS:
        params={"domain":"0000","model":model,"lang":"ind","id":tid,"key":KEY}
        url=base+"?"+urlencode(params)
        try:
         req=Request(url,headers={"User-Agent":"Indonesia-Coal-Terminal/1.0","Accept":"application/json"})
         with urlopen(req,timeout=20) as r: p=json.loads(r.read().decode("utf-8-sig"))
         d=p.get("data")
         keys=",".join(p.keys())
         print(f"OK | route={base.split('/v1/')[-1]} | model={model} | id={tid} | status={p.get('status')} | availability={p.get('data-availability')} | keys={keys} | shape={type(d).__name__}")
        except HTTPError as e:
         print(f"HTTP | route={base.split('/v1/')[-1]} | model={model} | id={tid} | {e.code}")
        except Exception as e:
         print(f"ERR | route={base.split('/v1/')[-1]} | model={model} | id={tid} | {type(e).__name__}")
        time.sleep(.4)
if __name__=="__main__": main()

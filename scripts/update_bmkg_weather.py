#!/usr/bin/env python3
"""Fetch and aggregate BMKG forecasts for all villages in the dashboard districts."""
from __future__ import annotations
import argparse, json, os, re, sys, tempfile, time, urllib.error, urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
WEATHER_FILE = DATA / "cuaca.json"
LOCATIONS_FILE = DATA / "cuaca-locations.json"
URL = "https://www.bmkg.go.id/publik/cuaca/{adm4}"
INTERVAL = 1.1
RETRIES = 3
LABELS = {0:"Cerah",1:"Cerah",2:"Cerah Berawan",3:"Berawan",4:"Berawan Tebal",10:"Udara Kabur",17:"Petir",45:"Kabut/Asap",60:"Hujan Ringan",61:"Hujan Ringan",63:"Hujan Sedang",65:"Hujan Lebat",95:"Hujan Petir",96:"Hujan Petir",99:"Hujan Petir"}
RANK = {0:0,1:0,2:0,3:0,4:0,10:0,45:0,60:1,61:1,63:2,17:3,65:3,95:3,96:3,99:3}

def norm(value):
    value = (value or "").lower().strip()
    value = re.sub(r"^(kabupaten|kab\.?|kota)\s+", "", value)
    return re.sub(r"[^a-z0-9]+", "", value)

def get_json(code):
    last = None
    for attempt in range(RETRIES):
        req = urllib.request.Request(URL.format(adm4=code), headers={
            "User-Agent": "Indonesia-Coal-Terminal/1.0",
            "Accept": "application/json"
        })
        try:
            with urllib.request.urlopen(req, timeout=30) as response:
                data = json.loads(response.read().decode("utf-8"))
            if not isinstance(data, dict):
                raise ValueError("response is not a JSON object")
            return data
        except urllib.error.HTTPError as exc:
            last = exc
            if exc.code not in (429, 500, 502, 503, 504):
                break
        except Exception as exc:
            last = exc
        if attempt < RETRIES - 1:
            wait = 10 * (2 ** attempt)
            print(f"RETRY | {code} | {last} | wait {wait}s", flush=True)
            time.sleep(wait)
    raise RuntimeError(f"{code}: BMKG request failed: {last}")

def extract(payload, area, village):
    loc = payload.get("lokasi") or {}
    if norm(loc.get("desa")) != norm(village["name"]):
        raise ValueError(f"village mismatch: expected {village['name']}, got {loc.get('desa')}")
    if loc.get("kecamatan") and norm(loc["kecamatan"]) != norm(area["kec"]):
        raise ValueError(f"district mismatch: expected {area['kec']}, got {loc['kecamatan']}")
    blocks = (payload.get("data") or [{}])[0].get("cuaca")
    if not isinstance(blocks, list) or len(blocks) != 3:
        raise ValueError("forecast must contain three daily blocks")
    result, analyses = {}, []
    for block in blocks:
        if not isinstance(block, list) or not block: raise ValueError("empty forecast block")
        rows = []
        for item in block:
            if not isinstance(item, dict) or not item.get("local_datetime"):
                raise ValueError("missing local_datetime")
            code = int(item.get("weather"))
            desc = item.get("weather_desc") or LABELS.get(code)
            if not desc: raise ValueError(f"unknown weather code {code}")
            temp = float(item["t"])
            if not -100 <= temp <= 100: raise ValueError(f"temperature out of range: {temp}")
            if item.get("analysis_date"):
                analyses.append(datetime.fromisoformat(item["analysis_date"].replace("Z","+00:00")))
            rows.append({"date":item["local_datetime"][:10],"desc":desc,"rank":RANK.get(code,0),"temp":temp})
        dates = {r["date"] for r in rows}
        if len(dates) != 1:
            raise ValueError("forecast block contains multiple local dates")
        result[next(iter(dates))] = rows
    if len(result) != 3 or not analyses:
        raise ValueError("forecast dates or analysis_date incomplete")
    return result, max(analyses)

def summarise(rows):
    top = max(x["rank"] for x in rows)
    candidates = Counter(x["desc"] for x in rows if x["rank"] == top)
    condition = sorted(candidates.items(), key=lambda x: (-x[1], x[0]))[0][0]
    return [condition, round(min(x["temp"] for x in rows),1), round(max(x["temp"] for x in rows),1)]

def summary(text):
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path,"a",encoding="utf-8") as f:
            f.write(text+"\n")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    old = json.loads(WEATHER_FILE.read_text(encoding="utf-8"))
    mapping = json.loads(LOCATIONS_FILE.read_text(encoding="utf-8"))
    if len(mapping.get("areas",[])) != 15 or mapping.get("totalVillages") != 206 or mapping.get("supportedVillages") != 202 or mapping.get("unsupportedVillages") != 4:
        raise RuntimeError("ADM4 mapping must contain 15 districts, 202 supported and 4 unsupported villages")
    collected = {a["kode"]:defaultdict(list) for a in mapping["areas"]}
    mapped_total = sum(len(a["villages"]) for a in mapping["areas"])
    total = sum(1 for a in mapping["areas"] for v in a["villages"] if v.get("supported", True))
    done, errors, analyses = 0, [], []
    for area in mapping["areas"]:
        for village in area["villages"]:
            if not village.get("supported", True):
                continue
            try:
                payload = get_json(village["adm4"])
                daily, analysis = extract(payload, area, village)
                analyses.append(analysis)
                for day, rows in daily.items():
                    collected[area["kode"]][day].extend(rows)
                done += 1
                if done % 20 == 0 or done == total:
                    print(f"PROGRESS | {done}/{total}", flush=True)
            except Exception as exc:
                errors.append(f"{area['kec']} / {village['name']} ({village['adm4']}): {exc}")
                print("FAIL | "+errors[-1], flush=True)
            time.sleep(INTERVAL)
    if errors or done != total:
        raise RuntimeError(f"{len(errors)} failed of {total}; previous cuaca.json preserved. "+" | ".join(errors[:12]))
    min_analysis, max_analysis = min(analyses), max(analyses)
    if (max_analysis-min_analysis).total_seconds() > 6*3600:
        raise RuntimeError("BMKG analysis_date differs by more than six hours across locations")
    days = sorted({d for district in collected.values() for d in district})
    if len(days) != 3:
        raise RuntimeError(f"inconsistent forecast dates: {days}")
    for code, district in collected.items():
        if set(district) != set(days) or any(not district[d] for d in days):
            raise RuntimeError(f"incomplete forecast for {code}")
    now = datetime.now(ZoneInfo("Asia/Jakarta"))
    new = dict(old)
    new["asOf"] = now.date().isoformat()
    new["taken"] = now.strftime("%d-%m-%Y %H:%M WIB")
    new["days"] = days
    new["analysisDate"] = max_analysis.astimezone(timezone.utc).isoformat().replace("+00:00","Z")
    new["source"] = "BMKG Data Terbuka - Prakiraan Cuaca Kelurahan/Desa"
    new["sourceUrl"] = "https://www.bmkg.go.id/data/prakiraan-cuaca"
    new["aggregationMethod"] = "Kondisi cuaca terberat yang muncul pada seluruh jam prakiraan di desa/kelurahan yang didukung BMKG; suhu adalah rentang minimum-maksimum seluruh titik prakiraan yang tersedia. Empat dari 206 desa/kelurahan belum tersedia pada endpoint BMKG dan tidak diestimasi."
    new["coverage"] = {"districts":15,"villages":done,"villagesInMapping":mapped_total,"unsupportedVillages":mapping["unsupportedVillages"],
        "analysisDateMin":min_analysis.astimezone(timezone.utc).isoformat().replace("+00:00","Z"),
        "analysisDateMax":max_analysis.astimezone(timezone.utc).isoformat().replace("+00:00","Z")}
    new_areas = []
    for old_area in old["areas"]:
        row = dict(old_area)
        row["w"] = [summarise(collected[row["kode"]][d]) for d in days]
        new_areas.append(row)
    new["areas"] = new_areas
    changed = (days != old.get("days") or new["analysisDate"] != old.get("analysisDate")
        or [a["w"] for a in new_areas] != [a["w"] for a in old["areas"]])
    print("RESULT | " + str(done) + "/" + str(mapped_total) + " mapped villages; " + str(total) + " supported; " + str(len(days)) + " days; changed=" + str(changed), flush=True)
    for area in new_areas:
        print("SUMMARY | "+area["kec"]+" | "+" ; ".join(
            f"{d}: {v[0]} ({v[1]}-{v[2]} C)" for d,v in zip(days,area["w"])), flush=True)
    if args.dry_run:
        print("DRY RUN | cuaca.json not written", flush=True)
        summary("## BMKG dry run\n\n" + str(done) + "/" + str(mapped_total) + " mapped villages; " + str(total) + " supported; 3 days.")
        return
    if not changed:
        print("NO CHANGE | no commit needed", flush=True)
        with open(os.environ.get("GITHUB_OUTPUT","/dev/null"),"a",encoding="utf-8") as f:
            f.write("changed=false\n")
        summary("## BMKG update\n\nNo change. " + str(done) + "/" + str(mapped_total) + " mapped villages; " + str(total) + " supported.")
        return
    fd, tmp = tempfile.mkstemp(prefix="cuaca-",suffix=".json",dir=DATA)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as f:
            json.dump(new,f,ensure_ascii=False,indent=2)
            f.write("\n")
        json.loads(Path(tmp).read_text(encoding="utf-8"))
        Path(tmp).replace(WEATHER_FILE)
    finally:
        if Path(tmp).exists():
            Path(tmp).unlink()
    with open(os.environ.get("GITHUB_OUTPUT","/dev/null"),"a",encoding="utf-8") as f:
        f.write("changed=true\n")
    summary("## BMKG update\n\n" + str(done) + "/" + str(mapped_total) + " mapped villages; " + str(total) + " supported; 4 unsupported; 3 days. District condition is the most adverse observed forecast.")

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR | {exc}",file=sys.stderr,flush=True)
        summary(f"## BMKG update failed\n\n{exc}\n\ncuaca.json preserved.")
        sys.exit(1)

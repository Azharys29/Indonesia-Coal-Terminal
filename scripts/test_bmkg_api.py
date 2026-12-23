#!/usr/bin/env python3
"""Smoke-test BMKG's documented open forecast endpoint against current ADM4 IDs."""
# Trigger initial workflow run after registration.
import json
import sys
import time
import urllib.error
import urllib.request

# One real village from each dashboard district, derived from the 2025
# administrative-region dataset. This tests endpoint compatibility only;
# it does not select a representative forecast for the whole district.
SAMPLES = {
    "Sangatta Utara": "64.08.04.2001",
    "Bengalon": "64.08.09.2001",
    "Tabang": "64.02.12.2001",
    "Tenggarong Seberang": "64.02.16.2001",
    "Muara Lawa": "64.07.09.2001",
    "Batu Sopang": "64.01.01.2009",
    "Sambaliung": "64.03.03.1013",
    "Tanta": "63.09.03.2001",
    "Paringin": "63.11.06.1023",
    "Satui": "63.10.04.2004",
    "Kusan Hulu": "63.10.05.2001",
    "Lawang Kidul": "16.03.07.1001",
    "Merapi Barat": "16.04.09.2010",
    "Montallat": "62.05.01.1001",
    "Laung Tuhup": "62.12.03.1003",
}

def main():
    passed = 0
    failed = []
    for district, code in SAMPLES.items():
        url = f"https://www.bmkg.go.id/publik/cuaca/{code}"
        req = urllib.request.Request(url, headers={"User-Agent": "Indonesia-Coal-Terminal/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=25) as response:
                if response.status != 200:
                    raise RuntimeError(f"HTTP {response.status}")
                payload = json.loads(response.read().decode("utf-8"))
            location = payload.get("lokasi") or {}
            days = (payload.get("data") or [{}])[0].get("cuaca") or []
            records = [row for day in days if isinstance(day, list) for row in day if isinstance(row, dict)]
            if not location.get("desa") or not records:
                raise ValueError("JSON valid tetapi field lokasi/forecast tidak lengkap")
            print(f"PASS | {district} | {code} | {location.get('desa')} | {len(records)} forecast rows")
            passed += 1
        except Exception as exc:
            failed.append((district, code, str(exc)))
            print(f"FAIL | {district} | {code} | {exc}")
        time.sleep(1.1)
    print(f"\nHasil smoke test: {passed}/{len(SAMPLES)} berhasil, {len(failed)} gagal.")
    if failed:
        sys.exit(1)

if __name__ == "__main__":
    main()

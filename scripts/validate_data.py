#!/usr/bin/env python3
"""Validate dashboard data files without changing source data."""
# Triggered on pushes, manually, and daily by GitHub Actions.
from __future__ import annotations
import json
import os
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
checks: list[tuple[str, bool, str]] = []

def check(label: str, ok: bool, detail: str) -> None:
    checks.append((label, ok, detail))

def load(name: str):
    path = DATA / name
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        check(name, False, f"JSON tidak dapat dibaca: {exc}")
        return None

def valid_date(value) -> bool:
    try:
        date.fromisoformat(value)
        return True
    except (TypeError, ValueError):
        return False

pasar = load("pasar.json")
if isinstance(pasar, dict):
    check("pasar.json: struktur", all(k in pasar for k in ("updated", "periods", "hba", "australia", "log")), "field utama tersedia")
    check("pasar.json: tanggal", valid_date(pasar.get("updated")), f"updated={pasar.get('updated')}")
    australia = pasar.get("australia")
    check("pasar.json: harga Australia", isinstance(australia, list) and len(australia) > 0 and all(isinstance(row, list) and len(row) >= 2 and isinstance(row[0], str) and isinstance(row[1], (int, float)) and row[1] > 0 for row in australia), "seri harga dan nilai numerik tersedia")
    if pasar.get("australiaAsOf"):
        import re
        asof_ok = bool(re.fullmatch(r"\d{4}-\d{2}", str(pasar["australiaAsOf"])))
        check("pasar.json: periode sumber Australia", asof_ok, "format periode YYYY-MM")
    periods = pasar.get("periods", [])
    series = pasar.get("hba", {})
    check("pasar.json: seri HBA", isinstance(periods, list) and isinstance(series, dict) and bool(series), "periode dan seri tersedia")
    if isinstance(periods, list) and isinstance(series, dict):
        for key, values in series.items():
            ok = isinstance(values, list) and len(values) == len(periods) and all(v is None or isinstance(v, (int, float)) for v in values)
            check(f"pasar.json: {key}", ok, f"{len(values) if isinstance(values, list) else 'bukan array'} nilai untuk {len(periods)} periode")

emiten = load("emiten.json")
if isinstance(emiten, list):
    codes = [x.get("code") for x in emiten if isinstance(x, dict)]
    check("emiten.json: daftar", len(emiten) > 0 and len(codes) == len(emiten) and len(set(codes)) == len(codes), f"{len(emiten)} emiten; kode unik")
    for row in emiten:
        if not isinstance(row, dict):
            check("emiten.json: record", False, "record bukan object")
            continue
        check(f"emiten {row.get('code', '?')}: sumber", isinstance(row.get("src"), list) and len(row["src"]) > 0, "referensi sumber tersedia" if row.get("src") else "referensi sumber belum ada")

katalis = load("katalis.json")
if isinstance(katalis, dict):
    items = katalis.get("items")
    check("katalis.json: struktur", isinstance(items, list) and len(items) > 0, f"{len(items) if isinstance(items, list) else 0} item")
    check("katalis.json: tanggal", valid_date(katalis.get("asOf")), f"asOf={katalis.get('asOf')}")
    for i, item in enumerate(items or []):
        ok = isinstance(item, dict) and bool(item.get("title")) and str(item.get("url", "")).startswith("https://")
        check(f"katalis item {i+1}", ok, "judul dan tautan HTTPS tersedia")

modul = load("modul.json")
if isinstance(modul, dict):
    rivers = (modul.get("rivers") or {}).get("items", [])
    check("modul.json: tanggal", valid_date(modul.get("asOf")), f"asOf={modul.get('asOf')}")
    check("modul.json: pasang surut", isinstance(rivers, list) and len(rivers) > 0, f"{len(rivers) if isinstance(rivers, list) else 0} lokasi")
    for river in rivers or []:
        tide = river.get("tide", []) if isinstance(river, dict) else []
        check(f"pasang surut {river.get('name', '?') if isinstance(river, dict) else '?'}", isinstance(tide, list) and len(tide) > 0, f"{len(tide) if isinstance(tide, list) else 0} titik")

locations = load("cuaca-locations.json")
if isinstance(locations, dict):
    location_areas = locations.get("areas", [])
    village_codes = [v.get("adm4") for a in location_areas if isinstance(a, dict) for v in a.get("villages", []) if isinstance(v, dict)]
    supported_codes = [v.get("adm4") for a in location_areas if isinstance(a, dict) for v in a.get("villages", []) if isinstance(v, dict) and v.get("supported", True)]
    check("cuaca-locations.json: cakupan", len(location_areas) == 15 and len(village_codes) == 206, str(len(location_areas)) + " kecamatan; " + str(len(village_codes)) + " desa/kelurahan")
    check("cuaca-locations.json: kode ADM4", len(set(village_codes)) == len(village_codes) and all(isinstance(x, str) and len(x.split(".")) == 4 for x in village_codes), "kode ADM4 unik dan lengkap")
    check("cuaca-locations.json: dukungan BMKG", len(supported_codes) == 202 and len(village_codes) - len(supported_codes) == 4, str(len(supported_codes)) + " didukung; " + str(len(village_codes)-len(supported_codes)) + " belum tersedia")
cuaca = load("cuaca.json")
if isinstance(cuaca, dict):
    days, areas = cuaca.get("days"), cuaca.get("areas")
    check("cuaca.json: tanggal", valid_date(cuaca.get("asOf")), f"asOf={cuaca.get('asOf')}")
    if cuaca.get("analysisDate"):
        try:
            from datetime import datetime
            datetime.fromisoformat(cuaca["analysisDate"].replace("Z", "+00:00"))
            timestamp_ok = True
        except (TypeError, ValueError):
            timestamp_ok = False
        check("cuaca.json: waktu sumber BMKG", timestamp_ok, "analysisDate tersedia dan valid")
    if cuaca.get("coverage"):
        coverage = cuaca["coverage"]
        check("cuaca.json: cakupan BMKG", coverage.get("districts") == 15 and coverage.get("villages") == 202 and coverage.get("villagesInMapping") == 206 and coverage.get("unsupportedVillages") == 4, str(coverage.get("villages")) + "/" + str(coverage.get("villagesInMapping")) + " desa/kelurahan; " + str(coverage.get("unsupportedVillages")) + " belum tersedia")
    check("cuaca.json: cakupan", isinstance(days, list) and len(days) > 0 and isinstance(areas, list) and len(areas) > 0, f"{len(areas) if isinstance(areas, list) else 0} area; {len(days) if isinstance(days, list) else 0} hari")
    if isinstance(days, list) and isinstance(areas, list):
        for area in areas:
            if not isinstance(area, dict):
                check("cuaca area", False, "record bukan object")
                continue
            forecast = area.get("w")
            ok = isinstance(forecast, list) and len(forecast) == len(days) and all(isinstance(v, list) and len(v) >= 3 for v in forecast)
            check(f"cuaca {area.get('kec', '?')}", ok, f"{len(forecast) if isinstance(forecast, list) else 0} prakiraan untuk {len(days)} hari")

bps = load("bps-ekspor.json")
if isinstance(bps, dict):
    bps_series = bps.get("series")
    periods = [x.get("period") for x in bps_series if isinstance(x, dict)] if isinstance(bps_series, list) else []
    period_ok = bool(periods) and periods == sorted(set(periods)) and all(re.fullmatch(r"\d{4}-\d{2}", str(x)) for x in periods)
    check("bps-ekspor.json: struktur", bps.get("weightTableId") == 2324 and bps.get("valueTableId") == 2323 and isinstance(bps_series, list) and len(bps_series) > 0, "tabel berat 2324 dan nilai 2323 tersedia")
    complete = [x.get("period") for x in bps_series if isinstance(x, dict) and isinstance(x.get("weightThousandTon"), (int,float)) and x["weightThousandTon"] > 0 and isinstance(x.get("valueMillionUSD"), (int,float)) and x["valueMillionUSD"] > 0]
    check("bps-ekspor.json: periode", period_ok and len(complete) >= 3 and bps.get("asOf") == complete[-1], f"asOf={bps.get('asOf')}; {len(periods)} bulan; {len(complete)} lengkap")
    check("bps-ekspor.json: nilai", all((x.get("weightThousandTon") is None or isinstance(x.get("weightThousandTon"), (int,float)) and x["weightThousandTon"] > 0) and (x.get("valueMillionUSD") is None or isinstance(x.get("valueMillionUSD"), (int,float)) and x["valueMillionUSD"] > 0) for x in bps_series if isinstance(x, dict)), "nilai kosong dipertahankan; angka yang tersedia positif")
    check("bps-ekspor.json: atribusi", bps.get("attribution") == "Layanan ini menggunakan API Badan Pusat Statistik (BPS).", "atribusi BPS sesuai ketentuan")
    check("bps-ekspor.json: sumber", str(bps.get("sourcePage","")).startswith("https://") and bool(bps.get("weightLastUpdated")) and bool(bps.get("valueLastUpdated")), "tautan sumber dan waktu pembaruan tersedia")


bps_trade = load("bps-destinasi.json")
if isinstance(bps_trade, dict):
    trade_dest = bps_trade.get("destinations")
    trade_monthly = bps_trade.get("monthlyDestinations")
    trade_codes = [x.get("code") for x in bps_trade.get("hsCodes", []) if isinstance(x, dict)]
    expected_codes = ["27011100", "27011210", "27011290", "27011900"]
    check("bps-destinasi.json: kode HS", trade_codes == expected_codes, f"kode tercakup: {trade_codes}")
    check("bps-destinasi.json: tahun", bps_trade.get("years") == [2024, 2025, 2026], f"tahun={bps_trade.get('years')}")
    check("bps-destinasi.json: negara tujuan", isinstance(trade_dest, list) and len(trade_dest) > 0 and all(isinstance(x, dict) and bool(str(x.get("country","")).strip()) and x.get("year") in [2024,2025,2026] and isinstance(x.get("valueUSD"), (int,float)) and x["valueUSD"] >= 0 and isinstance(x.get("netWeightKg"), (int,float)) and x["netWeightKg"] >= 0 for x in trade_dest), f"{len(trade_dest) if isinstance(trade_dest,list) else 0} baris negara-tahun")
    trade_periods = [x.get("period") for x in trade_monthly if isinstance(x, dict)] if isinstance(trade_monthly, list) else []
    check("bps-destinasi.json: seri bulanan", bool(trade_periods) and trade_periods == sorted(trade_periods) and all(re.fullmatch(r"\d{4}-\d{2}", str(x)) for x in trade_periods), f"{len(trade_periods)} baris negara-bulan")
    check("bps-destinasi.json: periode terakhir", bps_trade.get("asOf") == max(trade_periods) if trade_periods else False, f"asOf={bps_trade.get('asOf')}")
    check("bps-destinasi.json: HS breakdown", isinstance(bps_trade.get("hsBreakdown"), list) and len(bps_trade["hsBreakdown"]) == 12, f"{len(bps_trade.get('hsBreakdown', []))} baris tahun-kode")
    check("bps-destinasi.json: atribusi", bps_trade.get("attribution") == "Layanan ini menggunakan API Badan Pusat Statistik (BPS).", "atribusi BPS sesuai ketentuan")
    check("bps-destinasi.json: cakupan", "bukan keseluruhan ekspor batubara" in str(bps_trade.get("coverageNote","")).lower() and bool(bps_trade.get("definition")), "cakupan parsial dan definisi dinyatakan")
    check("bps-destinasi.json: rekonsiliasi BPS", isinstance(bps_trade.get("reconciliation"), dict) and bps_trade["reconciliation"].get("status") == "reconciled" and len(bps_trade["reconciliation"].get("periodsCompared", [])) >= 3, f"status={bps_trade.get('reconciliation', {}).get('status')}; {len(bps_trade.get('reconciliation', {}).get('periodsCompared', []))} periode dibandingkan")
    check("bps-destinasi.json: toleransi rekonsiliasi", isinstance(bps_trade.get("reconciliation"), dict) and bps_trade["reconciliation"].get("status") == "reconciled" and bps_trade["reconciliation"].get("maxAbsValueDifferencePct", 100) <= 0.01 and bps_trade["reconciliation"].get("maxAbsWeightDifferencePct", 100) <= 0.01, f"selisih maksimum nilai={bps_trade.get('reconciliation', {}).get('maxAbsValueDifferencePct')}; berat={bps_trade.get('reconciliation', {}).get('maxAbsWeightDifferencePct')}%")

failed = [item for item in checks if not item[1]]
print(f"Data checks: {len(checks) - len(failed)} lulus, {len(failed)} gagal.")
for label, ok, detail in checks:
    print(f"{'PASS' if ok else 'FAIL'} | {label} | {detail}")

summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
if summary_path:
    with open(summary_path, "a", encoding="utf-8") as summary:
        summary.write("# Indonesia Coal Terminal — pemeriksaan data\n\n")
        summary.write(f"**{len(checks) - len(failed)} lulus · {len(failed)} gagal**\n\n")
        summary.write("| Status | Pemeriksaan | Hasil |\n|---|---|---|\n")
        for label, ok, detail in checks:
            summary.write(f"| {'PASS' if ok else 'FAIL'} | {label} | {detail} |\n")

sys.exit(1 if failed else 0)

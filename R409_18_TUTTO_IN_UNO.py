#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
R409.18 - PIPELINE COMPLETA IN UN SOLO COMANDO.

Esegue in sequenza:
  1) recupero automatico dei file R409 necessari da GitHub (solo se mancanti);
  2) feature R409.11, analisi R409.12, LOOCV R409.13 e pairwise R409.14
     tramite R409_MASTER;
  3) trasferimento/ablation R409.16;
  4) robustezza R409.17;
  5) controlli di integrita' e rapporto finale unico.

Uso consigliato:
  py R409_18_TUTTO_IN_UNO.py

Oppure:
  py R409_18_TUTTO_IN_UNO.py "Estrazionales lotto.txt" benchmark_mattia_40.csv

Non modifica R408. Non crea VS sintetici e non dichiara dimostrata la formula
originale: valuta esclusivamente l'ordinamento dei riferimenti VS disponibili.
Richiede Python 3.9+ e connessione Internet solo per scaricare file mancanti.
"""
import csv
import json
import math
import subprocess
import sys
import urllib.request
from pathlib import Path
from datetime import datetime

BASE = "https://raw.githubusercontent.com/Lottopyrhon/Timeline/main/"
REQUIRED = [
    "timeline_r.py", "eventi.py",
    "R409_MASTER.py",
    "R409_11_FEATURE_MATTIA.py",
    "R409_12_ANALISI_MATTIA.py",
    "R409_13_LOOCV_MATTIA.py",
    "R409_14_PAIRWISE_MATTIA.py",
    "R409_16_ABLATION_STABILITY.py",
    "R409_17_ROBUSTEZZA_MATTIA.py",
    "benchmark_mattia_40.csv",
]
ARCHIVE_DEFAULT = "Estrazionales lotto.txt"
BENCH_DEFAULT = "benchmark_mattia_40.csv"

def say(s):
    print("\n" + "=" * 76 + "\n" + s + "\n" + "=" * 76, flush=True)

def download_if_missing(folder, name):
    p = folder / name
    if p.is_file() and p.stat().st_size:
        print("[OK] presente:", name, flush=True)
        return p
    url = BASE + name.replace(" ", "%20")
    print("[DOWNLOAD]", name, flush=True)
    req = urllib.request.Request(url, headers={"User-Agent": "R409-Research-Pipeline/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=90) as response:
            data = response.read()
        if not data:
            raise RuntimeError("download vuoto")
        p.write_bytes(data)
        print("[OK] scaricato:", name, f"({len(data)} byte)", flush=True)
        return p
    except Exception as exc:
        raise RuntimeError(f"Impossibile recuperare {name} da GitHub: {exc}") from exc

def read_csv(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        sample = f.read(12000)
    delim = ";" if sample.count(";") >= sample.count(",") else ","
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=delim))

def run(folder, script, args):
    cmd = [sys.executable, str(folder / script)] + [str(x) for x in args]
    print("\n>>>", subprocess.list2cmdline(cmd), flush=True)
    subprocess.run(cmd, cwd=str(folder), check=True)

def number(v):
    try:
        return float(str(v).strip().replace(",", "."))
    except Exception:
        return None

def main():
    folder = Path(__file__).resolve().parent
    archive_arg = sys.argv[1] if len(sys.argv) > 1 else ARCHIVE_DEFAULT
    bench_arg = sys.argv[2] if len(sys.argv) > 2 else BENCH_DEFAULT
    archive = Path(archive_arg).expanduser()
    if not archive.is_absolute():
        archive = folder / archive
    benchmark = Path(bench_arg).expanduser()
    if not benchmark.is_absolute():
        benchmark = folder / benchmark

    say("R409.18 - PREPARAZIONE AUTOMATICA")
    for name in REQUIRED:
        if name == ARCHIVE_DEFAULT:
            continue
        download_if_missing(folder, name)

    if not archive.is_file():
        # prova il nome archivio canonico del repository
        archive = download_if_missing(folder, ARCHIVE_DEFAULT)
    if not benchmark.is_file():
        benchmark = download_if_missing(folder, BENCH_DEFAULT)

    print("Archivio:", archive)
    print("Benchmark:", benchmark)
    print("Dimensione archivio:", archive.stat().st_size, "byte")
    print("Dimensione benchmark:", benchmark.stat().st_size, "byte")

    say("FASE 1/4 - MASTER: FEATURE, CORRELAZIONI, LOOCV E PAIRWISE")
    master = folder / "R409_MASTER_STUDIO.csv"
    run(folder, "R409_MASTER.py", [archive, benchmark, "--output", master])
    if not master.is_file():
        raise RuntimeError("R409_MASTER non ha prodotto il CSV atteso.")
    base_rows = read_csv(master)
    if not base_rows:
        raise RuntimeError("Il CSV master e' vuoto.")
    required_cols = ["ruota", "data", "VS_MATTIA", "PESO_RUOTA",
                     "T_base_6", "T_blocchi7_2", "S_base_6",
                     "T_blocchi7_3", "E18_SELF_2"]
    missing = [c for c in required_cols if c not in base_rows[0]]
    if missing:
        raise RuntimeError("Colonne mancanti nel master: " + ", ".join(missing))

    say("FASE 2/4 - ABLATION E TRASFERIMENTO TRA GRUPPI")
    ablation = folder / "R409_16_ABLATION_STABILITY.csv"
    run(folder, "R409_16_ABLATION_STABILITY.py", [master, "--output", ablation])
    if not ablation.is_file():
        raise RuntimeError("R409.16 non ha prodotto il CSV atteso.")

    say("FASE 3/4 - ROBUSTEZZA E CONFRONTO DEI CANDIDATI")
    robust = folder / "R409_17_ROBUSTEZZA_MATTIA.csv"
    run(folder, "R409_17_ROBUSTEZZA_MATTIA.py", [ablation, "--output", robust])
    if not robust.is_file():
        raise RuntimeError("R409.17 non ha prodotto il CSV atteso.")

    say("FASE 4/4 - RAPPORTO FINALE E CONTROLLI")
    ab_rows = read_csv(ablation)
    det = [r for r in ab_rows if r.get("tipo", "").strip() == "DETTAGLIO"]
    groups = sorted({r.get("gruppo", "").strip() for r in det if r.get("gruppo")})
    configs = read_csv(robust)
    if not configs:
        raise RuntimeError("Classifica robustezza vuota.")
    top = configs[:10]
    # baseline completa a sei feature alpha=1
    baseline = next((r for r in configs
                     if r.get("modello") == "SEI_FEATURE" and number(r.get("alpha")) == 1.0), None)
    # campione per gruppo/data e controlli VS/feature mancanti
    group_counts = {}
    bad = []
    for r in base_rows:
        g = str(r.get("ruota", "")).strip() + " " + str(r.get("data", "")).strip()
        group_counts[g] = group_counts.get(g, 0) + 1
        for c in required_cols:
            if number(r.get(c)) is None:
                bad.append({"gruppo": g, "terna": r.get("terna", r.get("combinazione", "")),
                            "campo": c, "valore": r.get(c, "")})
    report = {
        "motore": "R409.18_TUTTO_IN_UNO",
        "esecuzione": datetime.now().isoformat(timespec="seconds"),
        "archivio": str(archive),
        "benchmark": str(benchmark),
        "casi_master": len(base_rows),
        "gruppi_ruota_data": group_counts,
        "gruppi_validati_transfer": groups,
        "configurazioni_robustezza": len(configs),
        "baseline_SEI_FEATURE_alpha1": baseline,
        "top10_robustezza": top,
        "righe_con_feature_o_VS_mancanti": len(bad),
        "prime_anomalie": bad[:25],
        "file_prodotti": [
            "R409_MASTER_STUDIO.csv",
            "R409_16_ABLATION_STABILITY.csv",
            "R409_17_ROBUSTEZZA_MATTIA.csv",
            "R409_18_RAPPORTO_FINALE.json",
        ],
        "R408_modificato": False,
        "interpretazione": (
            "Le accuratezze sono confronti pairwise di ordinamento su riferimenti "
            "VS disponibili. Non sono percentuali di ricostruzione della formula "
            "originale. I gruppi e le coppie non equivalgono a osservazioni "
            "indipendenti; la validazione resta limitata al benchmark presente."
        ),
    }
    out_json = folder / "R409_18_RAPPORTO_FINALE.json"
    out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    say("PIPELINE COMPLETATA")
    print("Rapporto:", out_json)
    print("CSV master:", master)
    print("CSV ablation:", ablation)
    print("CSV robustezza:", robust)
    print("\nR408 NON e' stato modificato.")
    print("Nota: per una verifica realmente indipendente servono nuovi riferimenti VS pubblicati;")
    print("questo script automatizza tutte le analisi sui dati disponibili, non inventa nuovi dati.")

if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        print("\nERRORE: una fase della pipeline e' terminata con codice", exc.returncode)
        sys.exit(exc.returncode)
    except Exception as exc:
        print("\nERRORE PIPELINE:", exc)
        sys.exit(1)

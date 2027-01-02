#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
R410 - PIPELINE COMPLETA IN UN SOLO COMANDO.

1) recupera R409.18 e R410.1 se mancanti;
2) esegue la pipeline R409 completa sul benchmark Mattia;
3) esegue R410.1 contro i 10 V.S. ASU pubblicati per Napoli 19/12/2026;
4) produce un rapporto unico R410_RAPPORTO_COMPLETO.json.

Uso:
  py R410_TUTTO_IN_UNO.py
  py R410_TUTTO_IN_UNO.py "Estrazionales lotto.txt" benchmark_mattia_40.csv

Non modifica R408. I modelli R410 sono congelati: training sui 30 casi Mattia
degli altri tre gruppi; test sui 10 V.S. ASU di NA 19/12/2026.
"""
import json, subprocess, sys, urllib.request
from pathlib import Path
from datetime import datetime

BASE = "https://raw.githubusercontent.com/Lottopyrhon/Timeline/main/"

def get_file(folder, name):
    p = folder / name
    if p.is_file() and p.stat().st_size:
        return p
    req = urllib.request.Request(BASE + name, headers={"User-Agent": "R410-Validation/1.0"})
    with urllib.request.urlopen(req, timeout=90) as response:
        data = response.read()
    if not data:
        raise RuntimeError("Download vuoto: " + name)
    p.write_bytes(data)
    return p

def run(folder, script, args):
    cmd = [sys.executable, str(folder / script)] + [str(x) for x in args]
    print("\n>>>", subprocess.list2cmdline(cmd), flush=True)
    subprocess.run(cmd, cwd=str(folder), check=True)

def main():
    folder = Path(__file__).resolve().parent
    archive = sys.argv[1] if len(sys.argv) > 1 else "Estrazionales lotto.txt"
    benchmark = sys.argv[2] if len(sys.argv) > 2 else "benchmark_mattia_40.csv"
    for name in ("R409_18_TUTTO_IN_UNO.py", "R410_1_VALIDAZIONE_ASU.py"):
        get_file(folder, name)

    print("="*76)
    print("R410 - VALIDAZIONE ESTERNA ASU")
    print("="*76)
    run(folder, "R409_18_TUTTO_IN_UNO.py", [archive, benchmark])

    master = folder / "R409_MASTER_STUDIO.csv"
    if not master.is_file() or master.stat().st_size == 0:
        raise RuntimeError("R409 non ha prodotto R409_MASTER_STUDIO.csv")
    run(folder, "R410_1_VALIDAZIONE_ASU.py", [master])

    p = folder / "R410_1_VALIDAZIONE_ASU_RAPPORTO.json"
    if not p.is_file():
        raise RuntimeError("Rapporto R410.1 non trovato")
    result = json.loads(p.read_text(encoding="utf-8"))
    final = {
        "motore": "R410_TUTTO_IN_UNO",
        "esecuzione": datetime.now().isoformat(timespec="seconds"),
        "fase_R409": "completata",
        "fase_R410_1": "completata",
        "validazione_esterna": result,
        "file_prodotti": [
            "R409_MASTER_STUDIO.csv",
            "R409_16_ABLATION_STABILITY.csv",
            "R409_17_ROBUSTEZZA_MATTIA.csv",
            "R409_18_RAPPORTO_FINALE.json",
            "R410_1_VALIDAZIONE_ASU_DETTAGLIO.csv",
            "R410_1_VALIDAZIONE_ASU_RAPPORTO.json",
            "R410_RAPPORTO_COMPLETO.json",
        ],
        "R408_modificato": False,
    }
    out = folder / "R410_RAPPORTO_COMPLETO.json"
    out.write_text(json.dumps(final, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n" + "="*76)
    print("R410 COMPLETATO")
    print("Rapporto unico:", out)
    print("Confrontare prima di tutto le metriche metriche_vs_ASU dei tre modelli.")
    print("R408 NON e' stato modificato.")
    print("="*76)

if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as e:
        print("ERRORE: fase terminata con codice", e.returncode)
        sys.exit(e.returncode)
    except Exception as e:
        print("ERRORE R410:", e)
        sys.exit(1)

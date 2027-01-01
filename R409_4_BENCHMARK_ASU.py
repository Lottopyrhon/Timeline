#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""R409.4 - benchmark ASU con riferimenti pubblicati e verificabili.

Roma, estrazione 18/06/2026. Usa esclusivamente i 19 valori V.S.
pubblicati da As-universo nella pagina 120 del thread Timeline.
Non stima il V.S. e non modifica R408.

Uso:
  py R409_4_BENCHMARK_ASU.py "Estrazionales lotto.txt"
  py R409_4_BENCHMARK_ASU.py "Estrazionales lotto.txt" --output R409_4_BENCHMARK_ASU.csv
"""
from __future__ import annotations
import argparse, csv, json
from pathlib import Path
import timeline_r
from eventi import misura_eventi_ruota

# Fonte: thread LottoCED, Timeline, pagina 120.
# Elenco dei 10 casi con terzo numero 67 e dei 10 con terzo numero 63.
# 11-63-64 compare in entrambi gli elenchi: 19 terne uniche.
REFERENZE = [
    ("11-18-67", 17798),
    ("11-62-67", 24249),
    ("11-64-67", 15505),
    ("11-65-67", 22344),
    ("18-62-67", 24816),
    ("18-64-67", 16704),
    ("18-65-67", 22415),
    ("62-64-67", 23219),
    ("62-65-67", 27810),
    ("64-65-67", 20851),
    ("11-18-63", 4541),
    ("11-62-63", 7548),
    ("11-63-64", 2136),
    ("11-63-65", 5113),
    ("18-62-63", 10240),
    ("18-63-64", 4274),
    ("18-63-65", 6577),
    ("62-63-64", 7280),
    ("62-63-65", 12370),
]

def dim07_blocchi7(rows, terna, finestre, fase=0):
    rev = [set(nums) for _, nums in reversed(rows)]
    gruppo = set(terna)
    hits = [len(nums & gruppo) for nums in rev]
    spaziali, temporali = [], []
    for blocchi in finestre:
        inizio = fase
        fine = min(len(rev), fase + blocchi * 7)
        coperti = 0
        for pos in range(inizio, fine, 7):
            if any(hits[pos:min(pos + 7, fine)]):
                coperti += 1
        spaziali.append(coperti)
        temporali.append(sum(hits[inizio:fine]))
    return spaziali, temporali

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("archivio")
    ap.add_argument("--output", default="R409_4_BENCHMARK_ASU.csv")
    args = ap.parse_args()

    dati, sha = timeline_r.carica(args.archivio)
    data_target = timeline_r.data_iso("18/06/2026")
    rows = [r for r in dati["RO"] if r[0] <= data_target]
    if not rows or rows[-1][0] != data_target:
        raise SystemExit("Estrazione Roma 18/06/2026 non presente nell'archivio.")

    rev, prof = timeline_r.profili(rows, 7)
    finestre = timeline_r.FINESTRE[7]
    records = []
    for terna_txt, vs in REFERENZE:
        t = timeline_r.terna(terna_txt)
        s_base, t_base, pesi = timeline_r.misura(t, rev, prof, finestre, 7)
        s_b7, t_b7 = dim07_blocchi7(rows, t, finestre)
        eventi = misura_eventi_ruota(rows, t)
        rec = {
            "terna": terna_txt, "VS_AUTORE": vs,
            "S_base_1": s_base[0], "S_base_2": s_base[1], "S_base_3": s_base[2],
            "S_base_4": s_base[3], "S_base_5": s_base[4], "S_base_6": s_base[5],
            "T_base_1": t_base[0], "T_base_2": t_base[1], "T_base_3": t_base[2],
            "T_base_4": t_base[3], "T_base_5": t_base[4], "T_base_6": t_base[5],
            "S_blocchi7_1": s_b7[0], "S_blocchi7_2": s_b7[1], "S_blocchi7_3": s_b7[2],
            "S_blocchi7_4": s_b7[3], "S_blocchi7_5": s_b7[4], "S_blocchi7_6": s_b7[5],
            "T_blocchi7_1": t_b7[0], "T_blocchi7_2": t_b7[1], "T_blocchi7_3": t_b7[2],
            "T_blocchi7_4": t_b7[3], "T_blocchi7_5": t_b7[4], "T_blocchi7_6": t_b7[5],
            "P1": pesi[0], "P2": pesi[1], "P3": pesi[2],
            "PESO_RUOTA": sum(pesi) if all(x is not None for x in pesi) else None,
        }
        for dim in (18, 7):
            for fam in ("N1", "N2", "N3", "ANY", "SELF"):
                for j in (1, 2, 3):
                    rec[f"E{dim}_{fam}_{j}"] = eventi[f"E{dim}_{fam}_{j}"]
        records.append(rec)

    fields = list(records[0])
    with Path(args.output).open("w", encoding="utf-8-sig", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=fields, delimiter=";")
        wr.writeheader()
        wr.writerows(records)

    meta = {
        "motore": "R409_4_BENCHMARK_ASU",
        "sha256_archivio": sha,
        "ruota": "RO",
        "data": "2026-06-18",
        "casi_VS_ASU_verificati": len(records),
        "fonte_riferimenti": "LottoCED Timeline, pagina 120",
        "output": args.output,
        "nota": "Estrae caratteristiche; non calcola né pretende di ricostruire il V.S. originale. S_blocchi7 resta diagnostico.",
        "R408_modificato": False,
    }
    Path(args.output + ".json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(meta, ensure_ascii=False, indent=2))
    print("CSV salvato:", args.output)

if __name__ == "__main__":
    main()

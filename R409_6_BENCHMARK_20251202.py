#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""R409.6 - benchmark indipendente ASU, data 02/12/2025.

Estrae gli intermedi delle 15 terne pubblicate da ASU per il filtro:
spaziale sesta dimensione 133..146; temporale sesta dimensione 215..245.
Non stima il V.S.; confronta i dati storici e prepara il test fuori campione.

Uso:
  py R409_6_BENCHMARK_20251202.py "Estrazionales lotto.txt"
  py R409_6_BENCHMARK_20251202.py "Estrazionales lotto.txt" --output R409_6_BENCHMARK_20251202.csv
"""
from __future__ import annotations
import argparse, csv, json
from pathlib import Path
import timeline_r
from eventi import misura_eventi_ruota

DATA = "02/12/2025"
# Valori V.S. pubblicati da As-universo nel post #2.390.
# Correzione confermata nel post #2.392: TO 14-58-75 (non 15-58-75).
REFS = [
    ("TO", "14-41-86", 203),
    ("NA", "03-36-67", 222),
    ("TO", "14-58-75", 263),
    ("VE", "15-36-57", 299),
    ("VE", "36-37-69", 302),
    ("TO", "14-41-83", 314),
    ("PA", "08-14-47", 329),
    ("NA", "34-36-67", 332),
    ("VE", "36-49-55", 337),
    ("MI", "34-49-57", 338),
    ("VE", "37-49-73", 340),
    ("PA", "08-14-17", 342),
    ("PA", "08-17-44", 358),
    ("VE", "36-49-73", 381),
    ("VE", "03-36-49", 443),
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
    ap.add_argument("--output", default="R409_6_BENCHMARK_20251202.csv")
    args = ap.parse_args()

    dati, sha = timeline_r.carica(args.archivio)
    target = timeline_r.data_iso(DATA)
    finestre = timeline_r.FINESTRE[7]
    records = []
    for ruota, terna_txt, vs in REFS:
        rows = [r for r in dati[ruota] if r[0] <= target]
        if not rows or rows[-1][0] != target:
            raise SystemExit(f"Estrazione {DATA} non presente per {ruota}.")
        rev, prof = timeline_r.profili(rows, 7)
        t = timeline_r.terna(terna_txt)
        s_base, t_base, pesi = timeline_r.misura(t, rev, prof, finestre, 7)
        s_b7, t_b7 = dim07_blocchi7(rows, t, finestre)
        eventi = misura_eventi_ruota(rows, t)
        rec = {"ruota": ruota, "data": "2025-12-02", "terna": terna_txt, "VS_AUTORE": vs}
        for i, x in enumerate(s_base, 1): rec[f"S_base_{i}"] = x
        for i, x in enumerate(t_base, 1): rec[f"T_base_{i}"] = x
        for i, x in enumerate(s_b7, 1): rec[f"S_blocchi7_{i}"] = x
        for i, x in enumerate(t_b7, 1): rec[f"T_blocchi7_{i}"] = x
        for i, x in enumerate(pesi, 1): rec[f"P{i}"] = x
        rec["PESO_RUOTA"] = sum(pesi) if all(x is not None for x in pesi) else None
        for dim in (18, 7):
            for fam in ("N1", "N2", "N3", "ANY", "SELF"):
                for j in (1, 2, 3):
                    rec[f"E{dim}_{fam}_{j}"] = eventi[f"E{dim}_{fam}_{j}"]
        rec["FILTRO_S6_133_146"] = 133 <= s_b7[5] <= 146
        rec["FILTRO_T6_215_245"] = 215 <= t_b7[5] <= 245
        rec["FILTRO_ENTRAMBI"] = rec["FILTRO_S6_133_146"] and rec["FILTRO_T6_215_245"]
        records.append(rec)

    fields = list(dict.fromkeys(k for r in records for k in r))
    with Path(args.output).open("w", encoding="utf-8-sig", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=fields, delimiter=";", extrasaction="ignore")
        wr.writeheader()
        wr.writerows(records)
    meta = {
        "motore": "R409_6_BENCHMARK_20251202",
        "sha256_archivio": sha,
        "data": "2025-12-02",
        "casi_ASU": len(records),
        "casi_entro_filtro_s6_t6": sum(bool(r["FILTRO_ENTRAMBI"]) for r in records),
        "casi_con_s6_esatto_146": sum(r["S_blocchi7_6"] == 146 for r in records),
        "nota": "Intermedi estratti dall'archivio; VS autore solo come riferimento. Nessuna formula VS applicata.",
        "R408_modificato": False,
        "output": args.output,
    }
    Path(args.output + ".json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(meta, ensure_ascii=False, indent=2))
    print("CSV salvato:", args.output)

if __name__ == "__main__":
    main()

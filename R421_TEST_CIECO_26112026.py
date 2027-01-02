#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
R421 - TEST RIPRODUCIBILE 26/11/2026, DIECI RUOTE.

Scopo:
- calcolare in modo riproducibile la prima terna e la classifica 860 per ciascuna
  delle dieci ruote ordinarie;
- produrre separatamente i risultati dim 6 e dim 7, senza scegliere a posteriori
  la variante più favorevole;
- fissare archivio, data, ultima estrazione usata e checksum.

IMPORTANTE:
- R421 NON ricostruisce il V.S. originale e NON produce il grafico autentico
  "V.S. tutte": timeline_r restituisce un ORDINE_STIMATO sperimentale.
- La richiesta del post #2855297 è un confronto con i risultati ASU/Mattia.
  Finché non sono disponibili i loro valori del 26/11/2026, questo script
  produce il nostro lato del confronto, non una validazione cieca completata.
- Non modifica R408 né gli altri script.

Uso:
  py R421_TEST_CIECO_26112026.py "Estrazionales lotto.txt"

Output:
  R421_PRIMA_TERNA_26112026.csv
  R421_CLASSIFICHE_26112026.csv
  R421_RAPPORTO_26112026.json
"""
from __future__ import annotations
import argparse, csv, json
from pathlib import Path
from datetime import datetime
import timeline_r

DATA = "26/11/2026"
RUOTE = ("BA", "CA", "FI", "GE", "MI", "NA", "PA", "RO", "TO", "VE")

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("archivio", help="Archivio estrazioni usato anche dalla pipeline Timeline-R")
    ap.add_argument("--data", default=DATA)
    ap.add_argument("--output-prime", default="R421_PRIMA_TERNA_26112026.csv")
    ap.add_argument("--output-classifiche", default="R421_CLASSIFICHE_26112026.csv")
    ap.add_argument("--report", default="R421_RAPPORTO_26112026.json")
    args = ap.parse_args()

    dati, sha = timeline_r.carica(args.archivio)
    target = timeline_r.data_iso(args.data)
    prime = []
    classifiche = []
    ruote_meta = []

    for ruota in RUOTE:
        rows = [r for r in dati[ruota] if r[0] <= target]
        if not rows or rows[-1][0] != target:
            raise SystemExit(
                f"Estrazione {args.data} assente/inattiva per {ruota}; "
                "nessun risultato parziale viene pubblicato."
            )
        meta_ruota = {
            "ruota": ruota,
            "ultima_estrazione_usata": str(rows[-1][0]),
            "cinquina_riferimento": list(rows[-1][1]),
            "estrazioni_attive_disponibili": len(rows),
            "dimensioni": {}
        }

        for dim in (6, 7):
            risultati, popolazione = timeline_r.calcola(rows, dim, modo="860")
            if popolazione != 860 or len(risultati) != 860:
                raise RuntimeError(f"Popolazione inattesa {ruota} dim{dim}: {popolazione}/{len(risultati)}")
            primo = risultati[0]
            prime.append({
                "data": str(target), "ruota": ruota, "dimensione": dim,
                "prima_terna": primo["terna"],
                "ordine_stimato": primo["ordine_stimato"],
                "spaziali": json.dumps(primo["spaziali"], separators=(",", ":")),
                "temporali": json.dumps(primo["temporali"], separators=(",", ":")),
                "pesi_individuali": json.dumps(primo["pesi_individuali"], separators=(",", ":")),
                "peso": primo["peso"],
                "nota": "ORDINE_STIMATO sperimentale; non è V.S. originale"
            })
            for pos, r in enumerate(risultati, 1):
                classifiche.append({
                    "data": str(target), "ruota": ruota, "dimensione": dim,
                    "posizione": pos, "terna": r["terna"],
                    "ordine_stimato": r["ordine_stimato"],
                    "spaziali": json.dumps(r["spaziali"], separators=(",", ":")),
                    "temporali": json.dumps(r["temporali"], separators=(",", ":")),
                    "pesi_individuali": json.dumps(r["pesi_individuali"], separators=(",", ":")),
                    "peso": r["peso"]
                })
            meta_ruota["dimensioni"][str(dim)] = {
                "popolazione": popolazione,
                "prima_terna": primo["terna"],
                "ordine_stimato": primo["ordine_stimato"],
                "top10": [x["terna"] for x in risultati[:10]]
            }
        ruote_meta.append(meta_ruota)

    def write_csv(path, rows):
        with Path(path).open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), delimiter=";")
            w.writeheader()
            w.writerows(rows)

    write_csv(args.output_prime, prime)
    write_csv(args.output_classifiche, classifiche)
    report = {
        "motore": "R421_TEST_CIECO_26112026",
        "esecuzione": datetime.now().isoformat(timespec="seconds"),
        "data_test": str(target),
        "ruote": list(RUOTE),
        "ruote_calcolate": len(ruote_meta),
        "dimensioni_calcolate": [6, 7],
        "popolazione_per_ruota_e_dimensione": 860,
        "archivio": str(args.archivio),
        "sha256_archivio": sha,
        "dettaglio_ruote": ruote_meta,
        "output": [args.output_prime, args.output_classifiche],
        "R408_modificato": False,
        "stato": "RISULTATI SPERIMENTALI PRONTI PER CONFRONTO ESTERNO",
        "limite": (
            "La classifica è ORDINE_STIMATO del motore Timeline-R, non V.S. originale. "
            "Il post LottoCED #2855297 chiede il grafico V.S. tutte e la prima terna "
            "di ogni ruota per il 26/11/2026. Per completare il confronto servono i "
            "valori/grafici pubblicati da ASU e Mattia: non sono deducibili dal solo "
            "archivio estrazioni. Dim6 e dim7 sono mantenute separate."
        )
    }
    Path(args.report).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print("Creati:", args.output_prime, args.output_classifiche, args.report)

if __name__ == "__main__":
    main()

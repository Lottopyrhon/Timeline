#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""R409.5.1 - diagnostica della relazione aritmetica ASU (fix CSV).

Legge il CSV prodotto da R409_4. Applica la struttura aritmetica descritta
da ASU per Roma 18/06/2026, terna 11-63-64.

ATTENZIONE:
- la formula è verificata come identità sul caso 11-63-64;
- gli eventi individuali delle altre terne non sono ancora validati ASU;
- PESO_TUTTE non è presente nel benchmark e non viene inventato;
- quindi per le altre terne viene prodotto solo un parziale diagnostico,
  NON un V.S. previsto.

Uso:
  py R409_5_1_DIAGNOSTICA_FORMULA.py R409_4_BENCHMARK_ASU.csv
"""
from __future__ import annotations
import argparse, csv, json
from pathlib import Path

S_TEORICO = 412
T_TEORICO = 2884
CONTRAZIONE_TEORICA = 1624
PESO_TUTTE_ASU_ANCORA = 82

# Valori individuali ASU pubblicati per l'unico caso con dettaglio aritmetico.
EVENTI_ASU_ANCORA = {
    "E18_N1": (4, 12, 60),
    "E18_N2": (4, 9, 49),
    "E18_N3": (7, 12, 50),
}

def num(row, key):
    value = row.get(key, "")
    if value is None or str(value).strip() == "":
        raise ValueError(f"Campo mancante: {key}")
    return int(float(value))

def triple(row, prefix):
    return tuple(num(row, f"{prefix}_{i}") for i in (1, 2, 3))

def analizza(row):
    terna = row["terna"]
    spaziali = [num(row, f"S_blocchi7_{i}") for i in range(1, 7)]
    temporali = [num(row, f"T_blocchi7_{i}") for i in range(1, 7)]

    somma_s = sum(spaziali)
    # ASU tratta il sesto intervallo temporale come blocco di sette estrazioni.
    somma_t_pesata = sum(temporali[:5]) + 7 * temporali[5]
    delta_s = S_TEORICO - somma_s
    delta_t = T_TEORICO - somma_t_pesata

    eventi_locali = {f"E18_N{i}": triple(row, f"E18_N{i}") for i in (1, 2, 3)}
    somme_eventi_locali = {k: sum(v) for k, v in eventi_locali.items()}
    delta_eventi_locale = sum(somme_eventi_locali.values())

    # Questa è una quantità parziale: manca PESO_TUTTE.
    d_locale = delta_s + delta_t + delta_eventi_locale
    contrazione_locale = CONTRAZIONE_TEORICA - d_locale
    peso_ruota = num(row, "PESO_RUOTA")
    vs_parziale_locale = d_locale + peso_ruota - contrazione_locale

    out = {
        "terna": terna,
        "VS_ASU": num(row, "VS_AUTORE"),
        "somma_spaziali": somma_s,
        "scarto_spaziale": delta_s,
        "somma_temporali_pesata": somma_t_pesata,
        "scarto_temporale": delta_t,
        "eventi_N1_locale": str(eventi_locali["E18_N1"]),
        "eventi_N2_locale": str(eventi_locali["E18_N2"]),
        "eventi_N3_locale": str(eventi_locali["E18_N3"]),
        "somma_eventi_locale": delta_eventi_locale,
        "D_locale_non_validato": d_locale,
        "contrazione_locale_non_validata": contrazione_locale,
        "peso_ruota": peso_ruota,
        "VS_parziale_senza_peso_tutte_non_valido": vs_parziale_locale,
        "PESO_TUTTE": "",
        "VS_ricostruito": "",
        "stato": "EVENTI_E_PESO_TUTTE_NON_VALIDATI",
    }

    if terna == "11-63-64":
        eventi_asu = {k: sum(v) for k, v in EVENTI_ASU_ANCORA.items()}
        d_asu = delta_s + delta_t + sum(eventi_asu.values())
        c_asu = CONTRAZIONE_TEORICA - d_asu
        peso_tutte = PESO_TUTTE_ASU_ANCORA
        vs = d_asu + peso_ruota + peso_tutte - c_asu
        out.update({
            "eventi_N1_ASU": str(EVENTI_ASU_ANCORA["E18_N1"]),
            "eventi_N2_ASU": str(EVENTI_ASU_ANCORA["E18_N2"]),
            "eventi_N3_ASU": str(EVENTI_ASU_ANCORA["E18_N3"]),
            "somma_eventi_ASU": sum(eventi_asu.values()),
            "D_ASU": d_asu,
            "contrazione_ASU": c_asu,
            "PESO_TUTTE": peso_tutte,
            "VS_ricostruito": vs,
            "scarto_vs_ASU": vs - num(row, "VS_AUTORE"),
            "stato": "FORMULA_ARITMETICA_RIPRODOTTA_SUL_CASO_ASU",
        })
    return out

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input_csv", help="R409_4_BENCHMARK_ASU.csv")
    ap.add_argument("--output", default="R409_5_1_DIAGNOSTICA_FORMULA.csv")
    args = ap.parse_args()

    with Path(args.input_csv).open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f, delimiter=";"))
    if not rows:
        raise SystemExit("CSV vuoto.")
    required = ["terna", "VS_AUTORE", "PESO_RUOTA"]
    for k in required:
        if k not in rows[0]:
            raise SystemExit(f"Colonna richiesta assente: {k}")
    results = [analizza(r) for r in rows]
    fields = list(dict.fromkeys(k for result in results for k in result.keys()))
    with Path(args.output).open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, delimiter=";", extrasaction="ignore")
        w.writeheader()
        w.writerows(results)

    anchor = next((r for r in results if r["terna"] == "11-63-64"), None)
    meta = {
        "motore": "R409_5_DIAGNOSTICA_FORMULA",
        "casi_letti": len(rows),
        "casi_con_formula_completa": sum(bool(r["VS_ricostruito"]) for r in results),
        "ancora_11_63_64": anchor,
        "regole": {
            "somma_spaziali": "S1+S2+S3+S4+S5+S6",
            "somma_temporali": "T1+T2+T3+T4+T5+7*T6",
            "D": "(412-somma_spaziali)+(2884-somma_temporali_pesata)+somma_eventi_N1_N2_N3",
            "contrazione": "1624-D",
            "VS": "D+PESO_RUOTA+PESO_TUTTE-contrazione",
        },
        "avvertenze": [
            "Solo 11-63-64 dispone qui di eventi ASU dettagliati e PESO_TUTTE verificato.",
            "Gli eventi delle altre 18 terne sono output del motore e non riferimenti ASU.",
            "PESO_TUTTE delle altre terne è ignoto e non viene stimato.",
            "Il risultato non dimostra che la relazione sia generale.",
        ],
        "output": args.output,
    }
    Path(args.output + ".json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(meta, ensure_ascii=False, indent=2))
    print("CSV salvato:", args.output)

if __name__ == "__main__":
    main()

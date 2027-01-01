#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""R409.1 - verifica riproducibile degli intermedi ASU pubblicati.
Non modifica R408 e NON calcola il V.S. originale.
Uso:
  py R409_1_VERIFICA_ASU.py "Estrazionales lotto.txt"
  py R409_VERIFICA_ASU.py "Estrazionales lotto.txt" --ruota RO --data 18/06/2026 --terna 11-63-64
"""
from __future__ import annotations
import argparse
from datetime import date
import json
from pathlib import Path
import timeline_r
from eventi import misura_eventi_ruota, SOGLIE
from eventi_fast_r34 import prepara_eventi, misura_eventi_veloci

# Riferimenti confermati nel thread: ASU #2.244 / #2.246.
ROMA = {
    "ruota": "RO", "data": "18/06/2026", "terna": (11, 63, 64), "dim": 7,
    "vs_autore": 2136, "spaziali": (4, 11, 18, 26, 33, 141),
    "temporali": (8, 19, 29, 40, 50, 235),
    "peso_ruota_individuale": (188, 287, 245), "peso_ruota": 720,
    "peso_tutte_individuale": (26, 36, 20), "peso_tutte": 82,
    "eventi": {
        "E18_N1": (4, 12, 60), "E18_N2": (4, 9, 49), "E18_N3": (7, 12, 50),
        "E18_ANY": (18, 38, 73), "E18_SELF": (4, 8, 45),
    },
}

def misura_dim07_blocchi7(rows, terna, finestre, fase=0):
    """Verifica DIM07: finestre espresse in blocchi di 7 estrazioni.
    Le fasi 1..6 sono diagnostiche, non una correzione certificata.
    """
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

def diagnostica_fasi_dim07(rows, terna, finestre):
    out = {}
    for fase in range(7):
        s, t = misura_dim07_blocchi7(rows, terna, finestre, fase)
        out[str(fase)] = {"spaziali": s, "temporali": t}
    return out
def diagnostica_eventi_soglie_incl_riferimento(rows, terna, finestra=18):
    """Confronta la convenzione k-1 eventi storici: il riferimento corrente
    occupa il primo posto della soglia 13/25/91 ma non genera un successo.
    È solo diagnostica: non sostituisce il conteggio ufficiale finché non
    coincide su tutti i numeri e su più esempi ASU.
    """
    rev = [set(nums) for _, nums in reversed(rows)]
    out = {}
    for idx, n in enumerate(terna, 1):
        pos = [i for i, nums in enumerate(rev) if n in nums]
        storiche = [p for p in pos if p > 0]
        esiti = [
            any((p - finestra) <= q < p for q in pos)
            for p in storiche
        ]
        out[f"N{idx}"] = [sum(esiti[:max(0, k - 1)]) for k in SOGLIE]
    return out


def parse_args():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archivio", help="Archivio unificato Lotto, formato a 7 campi")
    p.add_argument("--ruota", default=ROMA["ruota"])
    p.add_argument("--data", default=ROMA["data"])
    p.add_argument("--terna", default="11-63-64")
    p.add_argument("--dim", type=int, default=7, choices=(6, 7))
    p.add_argument("--output", default="R409_1_VERIFICA_ASU.json")
    return p.parse_args()

def main():
    a = parse_args()
    w = timeline_r.ruota(a.ruota)
    d = timeline_r.data_iso(a.data)
    t = timeline_r.terna(a.terna)
    dati, sha = timeline_r.carica(a.archivio)
    rows = [r for r in dati[w] if r[0] <= d]
    if not rows or rows[-1][0] != d:
        raise SystemExit(f"Data {d:%d/%m/%Y} non presente come estrazione attiva per {w}")
    fin = timeline_r.FINESTRE[a.dim]
    rev, prof = timeline_r.profili(rows, a.dim)
    if a.dim == 6:
        from dim06_verificata import prepara
        prof = prepara(prof)
    s_precedenti, tt_precedenti, pesi = timeline_r.misura(t, rev, prof, fin, a.dim)
    if a.dim == 7:
        s, tt = misura_dim07_blocchi7(rows, t, fin, fase=0)
        fasi_dim07 = diagnostica_fasi_dim07(rows, t, fin)
    else:
        s, tt = s_precedenti, tt_precedenti
        fasi_dim07 = None
    eventi_lento = misura_eventi_ruota(rows, t)
    eventi_fast = misura_eventi_veloci(prepara_eventi(rows), t)

    report = {
        "motore": "R409_1_DIAGNOSTICA_ASU",
        "stato": "VERIFICA INTERMEDI - NON FORMULA V.S.",
        "archivio": str(Path(a.archivio)),
        "sha256_archivio": sha,
        "ruota": w, "data": d.isoformat(), "terna": "-".join(f"{n:02}" for n in t),
        "dim": a.dim, "estrazioni_attive_incluse": len(rows),
        "spaziali": list(s), "temporali": list(tt),
        "spaziali_precedente_per_estrazione": list(s_precedenti),
        "temporali_precedenti_per_estrazione": list(tt_precedenti),
        "diagnostica_allineamento_blocchi_dim07": fasi_dim07,
        "unita_dim07": "blocchi da 7 estrazioni (verifica sperimentale; riferimento Roma coincide)" if a.dim == 7 else "blocchi DIM06",
        "peso_ruota_individuale": pesi,
        "peso_ruota": sum(pesi) if all(x is not None for x in pesi) else None,
        "eventi_lento": eventi_lento,
        "eventi_fast": eventi_fast,
        "diagnostica_eventi_soglie_incl_riferimento_k_meno_1": diagnostica_eventi_soglie_incl_riferimento(rows, t),
        "peso_tutte_individuale": None,
        "peso_tutte": None,
        "VS_AUTORE": None,
        "VS_STIMATO": None,
    }

    if (w, d.isoformat(), t, a.dim) == ("RO", "2026-06-18", (11, 63, 64), 7):
        ref = ROMA
        checks = {
            "spaziali": list(s) == list(ref["spaziali"]),
            "temporali": list(tt) == list(ref["temporali"]),
            "peso_ruota_individuale": list(pesi) == list(ref["peso_ruota_individuale"]),
            "peso_ruota": report["peso_ruota"] == ref["peso_ruota"],
        }
        for key, expected in ref["eventi"].items():
            fam = key.split("_")[1]
            vals_slow = [eventi_lento[f"E18_{fam}_{i}"] for i in (1, 2, 3)]
            vals_fast = [eventi_fast[f"E18_{fam}_{i}"] for i in (1, 2, 3)]
            checks[f"eventi_{fam}_lento"] = vals_slow == list(expected)
            checks[f"eventi_{fam}_fast"] = vals_fast == list(expected)
            checks[f"eventi_{fam}_fast_vs_lento"] = vals_fast == vals_slow
        report["riferimento_ASU"] = {
            "VS_AUTORE": ref["vs_autore"],
            "spaziali": list(ref["spaziali"]), "temporali": list(ref["temporali"]),
            "spaziali_precedente_per_estrazione": list(s_precedenti),
            "temporali_precedenti_per_estrazione": list(tt_precedenti),
            "peso_ruota_individuale": list(ref["peso_ruota_individuale"]),
            "peso_ruota": ref["peso_ruota"],
            "peso_tutte_individuale": list(ref["peso_tutte_individuale"]),
            "peso_tutte": ref["peso_tutte"], "eventi": ref["eventi"],
        }
        report["verifiche"] = checks
        report["intermedi_ruota_conformi"] = all(checks.values())
        report["limiti"] = [
            "Peso tutte non implementato: non sostituire con una stima.",
            "Gli eventi sono diagnostici e non ancora conformi in tutte le famiglie; DIM07 è verificato separatamente.",
            "La formula che trasforma gli intermedi nel V.S. 2136 non è nota.",
            "Un singolo caso non dimostra accuratezza generale né il 98%.",
        ]

    Path(a.output).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"\nReport salvato: {a.output}")

if __name__ == "__main__":
    main()

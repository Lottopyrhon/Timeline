#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""R409 - verifica riproducibile degli intermedi ASU pubblicati.
Non modifica R408 e NON calcola il V.S. originale.
Uso:
  py R409_VERIFICA_ASU.py "Estrazionales lotto.txt"
  py R409_VERIFICA_ASU.py "Estrazionales lotto.txt" --ruota RO --data 18/06/2026 --terna 11-63-64
"""
from __future__ import annotations
import argparse
from datetime import date
import json
from pathlib import Path
import timeline_r
from eventi import misura_eventi_ruota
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

def misura_dim07_blocchi(rows, terna, finestre, fase=0):
    """Ipotesi DIM07: finestre espresse in blocchi di 6 estrazioni.
    Le fasi 1..5 sono diagnostiche, non una correzione certificata.
    """
    rev = [set(nums) for _, nums in reversed(rows)]
    gruppo = set(terna)
    hits = [len(nums & gruppo) for nums in rev]
    spaziali, temporali = [], []
    for blocchi in finestre:
        inizio = fase
        fine = min(len(rev), fase + blocchi * 6)
        coperti = 0
        for pos in range(inizio, fine, 6):
            if any(hits[pos:min(pos + 6, fine)]):
                coperti += 1
        spaziali.append(coperti)
        temporali.append(sum(hits[inizio:fine]))
    return spaziali, temporali

def diagnostica_fasi_dim07(rows, terna, finestre):
    out = {}
    for fase in range(6):
        s, t = misura_dim07_blocchi(rows, terna, finestre, fase)
        out[str(fase)] = {"spaziali": s, "temporali": t}
    return out
def parse_args():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archivio", help="Archivio unificato Lotto, formato a 7 campi")
    p.add_argument("--ruota", default=ROMA["ruota"])
    p.add_argument("--data", default=ROMA["data"])
    p.add_argument("--terna", default="11-63-64")
    p.add_argument("--dim", type=int, default=7, choices=(6, 7))
    p.add_argument("--output", default="R409_VERIFICA_ASU.json")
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
        s, tt = misura_dim07_blocchi(rows, t, fin, fase=0)
        fasi_dim07 = diagnostica_fasi_dim07(rows, t, fin)
    else:
        s, tt = s_precedenti, tt_precedenti
        fasi_dim07 = None
    eventi_lento = misura_eventi_ruota(rows, t)
    eventi_fast = misura_eventi_veloci(prepara_eventi(rows), t)

    report = {
        "motore": "R409_DIAGNOSTICA_ASU",
        "stato": "VERIFICA INTERMEDI - NON FORMULA V.S.",
        "archivio": str(Path(a.archivio)),
        "sha256_archivio": sha,
        "ruota": w, "data": d.isoformat(), "terna": "-".join(f"{n:02}" for n in t),
        "dim": a.dim, "estrazioni_attive_incluse": len(rows),
        "spaziali": list(s), "temporali": list(tt),
        "spaziali_precedente_per_estrazione": list(s_precedenti),
        "temporali_precedenti_per_estrazione": list(tt_precedenti),
        "diagnostica_allineamento_blocchi_dim07": fasi_dim07,
        "unita_dim07": "blocchi da 6 estrazioni (ipotesi da verificare)" if a.dim == 7 else "blocchi DIM06",
        "peso_ruota_individuale": pesi,
        "peso_ruota": sum(pesi) if all(x is not None for x in pesi) else None,
        "eventi_lento": eventi_lento,
        "eventi_fast": eventi_fast,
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
            "I riferimenti pubblicati per gli eventi sono confrontati con la finestra 18; DIM07 resta una misura separata.",
            "La formula che trasforma gli intermedi nel V.S. 2136 non è nota.",
            "Un singolo caso non dimostra accuratezza generale né il 98%.",
        ]

    Path(a.output).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"\nReport salvato: {a.output}")

if __name__ == "__main__":
    main()

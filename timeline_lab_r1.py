"""TIMELINE LAB R1 - laboratorio autonomo per confrontare DIM06/DIM07 e profili sperimentali.

Non modifica TIMELINE-R, R408 o il V.S. originale. Il punteggio prodotto è
esclusivamente V.S. EMULATO da vs_emulatore_v12.py.
Python 3.10+; richiede i moduli del progetto nella stessa cartella.
"""
from __future__ import annotations

import argparse
import csv
import itertools
import json
import statistics
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

import timeline_r as TR
import vs_emulatore_v12 as VS
from eventi import misura_eventi_ruota
from eventi_fast_r34 import misura_eventi_veloci, prepara_eventi

PROFILI = {
    "DIM06": ("originale_blocchi", 6),
    "DIM07": ("originale_estrazioni", 7),
    "DIM07.25": ("sperimentale_estrazioni", (12, 24, 36, 48, 60, 264)),
    "DIM07.50": ("sperimentale_estrazioni", (12, 24, 36, 48, 60, 300)),
    "DIM07.75": ("sperimentale_estrazioni", (12, 24, 36, 48, 60, 332)),
    "DIM08": ("sperimentale_estrazioni", (12, 24, 36, 48, 60, 400)),
}


def _popolazione(rows, modo):
    if modo == "860":
        pop = TR.candidati(rows[-1][1])
        if len(pop) != 860:
            raise AssertionError(f"Popolazione 860 attesa, ottenute {len(pop)} terne")
        return pop
    return list(itertools.combinations(range(1, 91), 3))


def _profili_generici(rows):
    """Stessa rappresentazione base usata da timeline_r.profili."""
    return TR.profili(rows, 7)


def _calcola_sperimentale(rows, finestre, modo):
    """Generalizzazione dichiaratamente sperimentale della misura DIM07."""
    necessari = max(finestre)
    if len(rows) < necessari:
        raise ValueError(f"Servono almeno {necessari} estrazioni attive; disponibili {len(rows)}")
    rev, prof = _profili_generici(rows)
    indice_eventi = prepara_eventi(rows)
    pop = _popolazione(rows, modo)

    matr = []
    for t in pop:
        mask = 0
        for n in t:
            mask |= prof[n][1]
        spaziali = [(mask & ((1 << f) - 1)).bit_count() for f in finestre]
        temporali = [sum(prof[n][0][f] for n in t) for f in finestre]
        pesi_ind = [prof[n][2] for n in t]
        peso = sum(pesi_ind) if all(x is not None for x in pesi_ind) else None
        matr.append((t, spaziali, temporali, pesi_ind, peso))

    colonne = ([[m[1][j] for m in matr] for j in range(6)]
               + [[m[2][j] for m in matr] for j in range(6)])
    colonne.append([m[4] for m in matr])
    versi = ["asc"] * 12 + ["desc"]
    ranghi = [TR.ranghi(c, v) if all(x is not None for x in c) else [None] * len(c)
              for c, v in zip(colonne, versi)]

    risultati = []
    for i, (t, sp, tp, pi, peso) in enumerate(matr):
        rs = [r[i] for r in ranghi]
        risultati.append({
            "terna": "-".join(f"{n:02}" for n in t),
            "spaziali": sp, "temporali": tp, "pesi_individuali": pi,
            "peso": peso, "ranghi_sperimentali": rs,
            "ordine_stimato": sum(rs) if all(x is not None for x in rs) else None,
            "eventi": misura_eventi_veloci(indice_eventi, t),
            "VS_AUTORE": None, "VS_STIMATO": None,
        })
    risultati.sort(key=lambda r: (r["ordine_stimato"] is None,
                                  r["ordine_stimato"] or 0, r["terna"]))
    return risultati, len(pop)


def _feature_csv(path, risultati):
    TR.scrivi_csv(path, risultati)


def _emula_vs(risultati):
    """Usa il modulo V.S. esistente senza duplicarne la formula."""
    with tempfile.TemporaryDirectory(prefix="timeline_lab_") as td:
        src = Path(td) / "features.csv"
        dst = Path(td) / "vs.csv"
        _feature_csv(src, risultati)
        VS.calcola(src, dst)
        with dst.open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f, delimiter=";"))
    by_terna = {}
    for r in rows:
        key = "-".join(f"{n:02}" for n in TR.terna(r["terna"]))
        by_terna[key] = r
    if len(by_terna) != len(risultati):
        raise RuntimeError(f"Output V.S. incompleto: {len(by_terna)} righe su {len(risultati)}")
    return by_terna


def _fmt_seq(values):
    return ",".join("-" if x is None else str(x) for x in values)


def _top_rows(risultati, vs_rows):
    ranked = []
    for r in risultati:
        v = vs_rows.get(r["terna"])
        if not v:
            continue
        score = int(float(v["VS_EMULATO"]))
        ranked.append((score, r, v))
    ranked.sort(key=lambda x: (-x[0], x[1]["terna"]))
    out = []
    for pos, (score, r, v) in enumerate(ranked[:10], 1):
        ev = r["eventi"]
        event_total = sum(int(x) for x in ev.values())
        out.append({
            "POS": pos, "TERNA": r["terna"], "VS": score,
            "RANGO": v.get("POS_EMU", pos),
            "SPAZ": _fmt_seq(r["spaziali"]),
            "TEMP": _fmt_seq(r["temporali"]),
            "PESO": "-" if r["peso"] is None else r["peso"],
            "RANGHI": _fmt_seq(r["ranghi_sperimentali"]),
            "EVENTI": event_total,
        })
    return out, ranked


def _write_csv(path, header, rows):
    with Path(path).open("w", encoding="utf-8-sig", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=header, delimiter=";", extrasaction="ignore")
        wr.writeheader()
        wr.writerows(rows)


def _eventi_audit(rows, popolazione, campione=12):
    """Confronta eventi.py e eventi_fast_r34 su un campione deterministico."""
    pop = _popolazione(rows, popolazione)
    indice = prepara_eventi(rows)
    test = pop[:min(campione, len(pop))]
    mismatch = []
    for t in test:
        lento = misura_eventi_ruota(rows, t)
        veloce = misura_eventi_veloci(indice, t)
        # Le chiavi sono identiche; normalizziamo i valori a interi.
        diff = {k: (lento.get(k), veloce.get(k)) for k in set(lento) | set(veloce)
                if lento.get(k) != veloce.get(k)}
        if diff:
            mismatch.append({"terna": "-".join(f"{n:02}" for n in t), "differenze": diff})
    return {"campione": len(test), "equivalenti": not mismatch, "differenze": mismatch}


def _confronto(tops):
    terne = Counter(); ambi = Counter(); numeri = Counter(); pos = defaultdict(list)
    for dim, righe in tops.items():
        for r in righe:
            t = tuple(map(int, r["TERNA"].split("-")))
            terne[r["TERNA"]] += 1
            for a in itertools.combinations(t, 2):
                ambi["-".join(f"{n:02}" for n in a)] += 1
            numeri.update(t)
            pos[r["TERNA"]].append((dim, int(r["POS"])))
    return terne, ambi, numeri, pos


def esegui(archivio, data, ruote, modo, output, includi_data=True):
    dati, sha = TR.carica(archivio)
    d = TR.data_iso(data)
    outdir = Path(output)
    outdir.mkdir(parents=True, exist_ok=True)
    manifest = {"laboratorio": "TIMELINE LAB R1", "data": str(d),
                "archivio_sha256": sha, "popolazione": modo,
                "nota_vs": "V.S. EMULATO; non è il V.S. originale ASU.",
                "profili": {}, "audit_eventi": {}}

    for w0 in ruote:
        w = TR.ruota(w0)
        rows = [r for r in dati[w] if r[0] < d or (includi_data and r[0] == d)]
        if not rows or (includi_data and rows[-1][0] != d):
            raise ValueError(f"Data {d} assente/inattiva sulla ruota {w}")
        if not includi_data and not any(r[0] == d for r in dati[w]):
            raise ValueError(f"Data {d} assente/inattiva sulla ruota {w}")

        audit = _eventi_audit(rows, modo)
        manifest["audit_eventi"][w] = audit
        tops = {}
        all_ranked = {}
        for nome, (tipo, cfg) in PROFILI.items():
            if nome == "DIM06":
                ris, n = TR.calcola(rows, 6, modo=modo)
            elif nome == "DIM07":
                ris, n = TR.calcola(rows, 7, modo=modo)
            else:
                ris, n = _calcola_sperimentale(rows, cfg, modo)
            vs_rows = _emula_vs(ris)
            top, ranked = _top_rows(ris, vs_rows)
            tops[nome] = top
            all_ranked[nome] = ranked
            _write_csv(outdir / f"LAB_R1_{w}_{nome}_TOP10.csv",
                       ["POS", "TERNA", "VS", "RANGO", "SPAZ", "TEMP", "PESO", "RANGHI", "EVENTI"], top)
            manifest["profili"].setdefault(w, {})[nome] = {
                "tipo": tipo, "finestre": list(TR.FINESTRE[6]) if nome == "DIM06" else
                            (list(TR.FINESTRE[7]) if nome == "DIM07" else list(cfg)),
                "corpi": n, "righe_v_s": len(vs_rows), "top10": top,
            }

        terne, ambi, numeri, pos = _confronto(tops)
        _write_csv(outdir / f"LAB_R1_{w}_TERNE_RICORRENTI.csv",
                   ["TERNA", "PRESENZE_TOP10", "POSIZIONI"],
                   [{"TERNA": t, "PRESENZE_TOP10": c,
                     "POSIZIONI": ",".join(f"{dim}:{p}" for dim, p in pos[t])}
                    for t, c in terne.most_common()])
        _write_csv(outdir / f"LAB_R1_{w}_AMBI_RICORRENTI.csv",
                   ["AMBO", "PRESENZE_TOP10"],
                   [{"AMBO": a, "PRESENZE_TOP10": c} for a, c in ambi.most_common()])
        _write_csv(outdir / f"LAB_R1_{w}_AMBATE_RICORRENTI.csv",
                   ["AMBATA", "PRESENZE_TOP10"],
                   [{"AMBATA": f"{n:02}", "PRESENZE_TOP10": c} for n, c in numeri.most_common()])

    (outdir / "LAB_R1_MANIFEST.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--archivio", help="Archivio locale; se omesso usa il repository GitHub")
    ap.add_argument("--data", required=True, help="Data, es. 24/12/2026")
    ap.add_argument("--ruote", nargs="+", required=True, help="Una o più ruote, es. NAZIONALE ROMA")
    ap.add_argument("--popolazione", choices=("860", "completa"), default="860")
    ap.add_argument("--output", default="RISULTATI_LAB_R1")
    ap.add_argument("--escludi-data", action="store_true")
    a = ap.parse_args(argv)
    result = esegui(a.archivio, a.data, a.ruote, a.popolazione, a.output,
                    includi_data=not a.escludi_data)
    print(json.dumps({"laboratorio": result["laboratorio"],
                      "data": result["data"], "archivio_sha256": result["archivio_sha256"],
                      "audit_eventi": result["audit_eventi"],
                      "cartella_output": str(Path(a.output).resolve())},
                     ensure_ascii=False, indent=2))

if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, RuntimeError, AssertionError) as e:
        raise SystemExit(f"ERRORE LAB R1: {e}")

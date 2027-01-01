"""TIMELINE LAB R2 - doppia classifica e verifica degli esiti a 1/2 estrazioni.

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
import math
from collections import Counter, defaultdict
from pathlib import Path

import timeline_r as TR
import vs_emulatore_v12 as VS
from eventi import misura_eventi_ruota
from eventi_fast_r34 import misura_eventi_veloci, prepara_eventi

VERSIONE = "R2"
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


def _consenso(tops):
    """Classifica consenso: ricorrenze delle terne, degli ambi e delle ambate.

    Il punteggio e' un indice sperimentale, non una probabilita':
    6 punti per ogni presenza della terna nei TOP10, 2 per ogni presenza
    di ciascun ambo componente, 1 per ogni presenza di ciascuna ambata.
    """
    tc, ac, nc, _ = _confronto(tops)
    tutte = set(tc)
    for t in tc:
        tutte.add(t)
    righe = []
    for tstr in tutte:
        t = tuple(map(int, tstr.split("-")))
        ambi_t = ["-".join(f"{n:02}" for n in a) for a in itertools.combinations(t, 2)]
        n_terna = tc.get(tstr, 0)
        n_ambi = sum(ac.get(a, 0) for a in ambi_t)
        n_ambate = sum(nc.get(n, 0) for n in t)
        score = 6*n_terna + 2*n_ambi + n_ambate
        righe.append({"TERNA": tstr, "CONSENSO": score,
                      "RIC_TERNA": n_terna, "RIC_AMBI": n_ambi,
                      "RIC_AMBATE": n_ambate})
    righe.sort(key=lambda x: (-x["CONSENSO"], -x["RIC_TERNA"],
                              -x["RIC_AMBI"], -x["RIC_AMBATE"], x["TERNA"]))
    return righe


def _estrazione_successiva(dati_ruota, data, offset):
    future = [r for r in dati_ruota if r[0] > data]
    return future[offset-1] if len(future) >= offset else None


def _esiti_top(top, estrazione):
    if estrazione is None:
        return {"disponibile": False, "data": None, "ambate": 0, "ambi": 0, "terne": 0}
    estratti = set(int(x) for x in estrazione[1])
    ambate = ambi = terne = 0
    for r in top:
        t = set(map(int, r["TERNA"].split("-")))
        k = len(t & estratti)
        ambate += k
        ambi += math.comb(k, 2)
        terne += int(k == 3)
    return {"disponibile": True, "data": str(estrazione[0]),
            "ambate": ambate, "ambi": ambi, "terne": terne}


def esegui(archivio, data, ruote, modo, output, includi_data=True):
    dati, sha = TR.carica(archivio)
    d = TR.data_iso(data)
    outdir = Path(output)
    outdir.mkdir(parents=True, exist_ok=True)
    manifest = {"laboratorio": "TIMELINE LAB R2", "data": str(d),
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
            _write_csv(outdir / f"LAB_R2_{w}_{nome}_TOP10.csv",
                       ["POS", "TERNA", "VS", "RANGO", "SPAZ", "TEMP", "PESO", "RANGHI", "EVENTI"], top)
            manifest["profili"].setdefault(w, {})[nome] = {
                "tipo": tipo, "finestre": list(TR.FINESTRE[6]) if nome == "DIM06" else
                            (list(TR.FINESTRE[7]) if nome == "DIM07" else list(cfg)),
                "corpi": n, "righe_v_s": len(vs_rows), "top10": top,
            }

        terne, ambi, numeri, pos = _confronto(tops)
        _write_csv(outdir / f"LAB_R2_{w}_TERNE_RICORRENTI.csv",
                   ["TERNA", "PRESENZE_TOP10", "POSIZIONI"],
                   [{"TERNA": t, "PRESENZE_TOP10": c,
                     "POSIZIONI": ",".join(f"{dim}:{p}" for dim, p in pos[t])}
                    for t, c in terne.most_common()])
        _write_csv(outdir / f"LAB_R2_{w}_AMBI_RICORRENTI.csv",
                   ["AMBO", "PRESENZE_TOP10"],
                   [{"AMBO": a, "PRESENZE_TOP10": c} for a, c in ambi.most_common()])
        _write_csv(outdir / f"LAB_R2_{w}_AMBATE_RICORRENTI.csv",
                   ["AMBATA", "PRESENZE_TOP10"],
                   [{"AMBATA": f"{n:02}", "PRESENZE_TOP10": c} for n, c in numeri.most_common()])
        consenso = _consenso(tops)
        _write_csv(outdir / f"LAB_R2_{w}_CLASSIFICA_CONSENSO_TOP10.csv",
                   ["POS", "TERNA", "CONSENSO", "RIC_TERNA", "RIC_AMBI", "RIC_AMBATE"],
                   [dict(POS=i, **r) for i, r in enumerate(consenso[:10], 1)])
        # La classifica predominanza resta quella prodotta dal V.S. emulato
        # sul profilo DIM07; il consenso e' una classifica indipendente.
        predominanza = tops.get("DIM07", [])
        _write_csv(outdir / f"LAB_R2_{w}_CLASSIFICA_PREDOMINANZA_TOP10.csv",
                   ["POS", "TERNA", "VS", "RANGO", "SPAZ", "TEMP", "PESO", "RANGHI", "EVENTI"],
                   predominanza)
        verifica = {}
        for colpo in (1, 2):
            estr = _estrazione_successiva(dati[w], d, colpo)
            verifica[f"COLPO_{colpo}"] = {
                "PREDOMINANZA": _esiti_top(predominanza, estr),
                "CONSENSO": _esiti_top(consenso[:10], estr),
            }
        _write_csv(outdir / f"LAB_R2_{w}_VERIFICA_1_2_COLPI.csv",
                   ["COLPO", "CLASSIFICA", "DATA_ESITO", "DISPONIBILE", "AMBATE", "AMBI", "TERNE"],
                   [{"COLPO": c, "CLASSIFICA": nome,
                     "DATA_ESITO": val["data"] or "", "DISPONIBILE": val["disponibile"],
                     "AMBATE": val["ambate"], "AMBI": val["ambi"], "TERNE": val["terne"]}
                    for c, blocco in verifica.items() for nome, val in blocco.items()])
        manifest.setdefault("classifiche", {})[w] = {
            "predominanza": predominanza,
            "consenso": consenso[:10],
            "verifica_1_2_colpi": verifica,
            "nota": "Consenso sperimentale; gli esiti sono conteggi descrittivi, non prova di previsione.",
        }

    (outdir / "LAB_R2_MANIFEST.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--archivio", help="Archivio locale; se omesso usa il repository GitHub")
    ap.add_argument("--data", required=True, help="Data, es. 24/12/2026")
    ap.add_argument("--ruote", nargs="+", required=True, help="Una o più ruote, es. NAZIONALE ROMA")
    ap.add_argument("--popolazione", choices=("860", "completa"), default="860")
    ap.add_argument("--output", default="RISULTATI_LAB_R2")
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
        raise SystemExit(f"ERRORE LAB R2: {e}")

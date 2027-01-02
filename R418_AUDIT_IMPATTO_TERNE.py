#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
R418 - AUDIT DI IMPATTO DELLE SINGOLE TERNE SULL'ENSEMBLE R410.
Input: R417_FEATURE_TERNE.csv (prodotto da R417).
Non riaddestra, non modifica predizioni, non applica correzioni e non tocca R408.

Calcola:
- confronto per terna fra rango ASU, rango ensemble e ranghi dei due modelli;
- quante coppie corrette/errate coinvolgono ciascuna terna;
- accuratezza pairwise ricalcolata escludendo a turno una terna;
- quanto cambia il risultato quando una terna viene esclusa;
- graduatoria delle terne che incidono maggiormente sugli errori.

L'esclusione è una diagnostica di influenza, NON una nuova validazione:
il denominatore cambia da 45 a 36 coppie e il campione resta lo stesso.
Uso: py R418_AUDIT_IMPATTO_TERNE.py
     py R418_AUDIT_IMPATTO_TERNE.py R417_FEATURE_TERNE.csv

Output:
- R418_IMPATTO_TERNE.csv
- R418_LEAVE_ONE_OUT.csv
- R418_RAPPORTO.json
"""
import csv, json, sys
from pathlib import Path
from datetime import datetime

EPS = 1e-10

def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        sample = f.read(8192)
    delim = ";" if sample.count(";") >= sample.count(",") else ","
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=delim))

def rank_pair(actual_i, actual_j, pred_i, pred_j):
    da = actual_i - actual_j
    dp = pred_i - pred_j
    if abs(da) < EPS or abs(dp) < EPS:
        return "PARITA"
    return "CORRETTA" if da * dp > 0 else "ERRATA"

def pair_metrics(rows, pred_key, excluded=None):
    selected = [i for i in range(len(rows)) if i != excluded]
    correct = wrong = ties = 0
    for pos, i in enumerate(selected):
        for j in selected[pos+1:]:
            status = rank_pair(float(rows[i]["VS_ASU"]), float(rows[j]["VS_ASU"]),
                               float(rows[i][pred_key]), float(rows[j][pred_key]))
            if status == "CORRETTA": correct += 1
            elif status == "ERRATA": wrong += 1
            else: ties += 1
    decided = correct + wrong
    return {"corrette": correct, "errate": wrong, "parita": ties,
            "decise": decided,
            "accuratezza": correct / decided if decided else None}

def main():
    folder = Path(__file__).resolve().parent
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else folder / "R417_FEATURE_TERNE.csv"
    if not src.is_absolute():
        src = folder / src
    if not src.is_file():
        raise FileNotFoundError("Manca " + str(src) + ". Mettere R417_FEATURE_TERNE.csv nella cartella dello script.")
    rows = read_csv(src)
    required = {"terna", "VS_ASU", "rango_ASU", "rango_ensemble"}
    optional = {"rango_senza_S", "rango_senza_T2"}
    if not rows or not required.issubset(rows[0]):
        raise ValueError("Colonne obbligatorie mancanti. Richieste: " + ", ".join(sorted(required)))
    available_optional = optional.intersection(rows[0].keys())
    if len(available_optional) < len(optional):
        missing = sorted(optional - available_optional)
        print("NOTA: colonne opzionali assenti:", ", ".join(missing))
        print("R418 calcolera' comunque l'impatto e il leave-one-out dell'ensemble.")
    if len(rows) != 10:
        print("ATTENZIONE: il file contiene", len(rows), "terne; l'analisi non assume più n=10.")
    for r in rows:
        for k in required - {"terna"}:
            r[k] = float(r[k])
        for k in available_optional:
            r[k] = float(r[k])

    # Confronto pairwise completo: ogni errore coinvolge due terne.
    impact = []
    for i, r in enumerate(rows):
        c = e = t = 0
        worst_partners = []
        for j, q in enumerate(rows):
            if i == j:
                continue
            status = rank_pair(r["VS_ASU"], q["VS_ASU"],
                               r["rango_ensemble"], q["rango_ensemble"])
            if status == "CORRETTA": c += 1
            elif status == "ERRATA":
                e += 1
                worst_partners.append(q["terna"])
            else: t += 1
        signed = r["rango_ensemble"] - r["rango_ASU"]
        impact.append({
            "terna": r["terna"], "VS_ASU": r["VS_ASU"],
            "rango_ASU": r["rango_ASU"], "rango_ensemble": r["rango_ensemble"],
            "errore_rango_firmato": round(signed, 6),
            "errore_rango_assoluto": round(abs(signed), 6),
            "coppie_corrette_coinvolte": c, "coppie_errate_coinvolte": e,
            "parita_coinvolte": t,
            "partner_errori": "|".join(worst_partners)
        })

    full = pair_metrics(rows, "rango_ensemble")
    loo = []
    for i, r in enumerate(rows):
        m_ens = pair_metrics(rows, "rango_ensemble", excluded=i)
        m_s = pair_metrics(rows, "rango_senza_S", excluded=i) if "rango_senza_S" in available_optional else None
        m_t2 = pair_metrics(rows, "rango_senza_T2", excluded=i) if "rango_senza_T2" in available_optional else None
        base = full["accuratezza"]
        delta = (m_ens["accuratezza"] - base) if base is not None and m_ens["accuratezza"] is not None else None
        loo.append({
            "terna_esclusa": r["terna"],
            "ensemble_corrette": m_ens["corrette"],
            "ensemble_errate": m_ens["errate"],
            "ensemble_decise": m_ens["decise"],
            "ensemble_accuratezza": m_ens["accuratezza"],
            "delta_vs_45_coppie": delta,
            "senza_S_accuratezza": m_s["accuratezza"] if m_s else None,
            "senza_T2_accuratezza": m_t2["accuratezza"] if m_t2 else None
        })

    # Ordine per numero di errori incidenti, poi residuo assoluto.
    impact.sort(key=lambda x: (-x["coppie_errate_coinvolte"], -x["errore_rango_assoluto"]))
    loo.sort(key=lambda x: (-(x["delta_vs_45_coppie"] if x["delta_vs_45_coppie"] is not None else -999),
                            x["terna_esclusa"]))

    # Quante volte le coppie errate sono incidenti a ogni terna: la somma
    # degli incidenti è 2 * errori pairwise (un errore ha due estremi).
    report = {
        "motore": "R418_AUDIT_IMPATTO_TERNE",
        "esecuzione": datetime.now().isoformat(timespec="seconds"),
        "sorgente": src.name,
        "casi": len(rows),
        "baseline_ensemble": full,
        "somma_errori_incidenti_terne": sum(x["coppie_errate_coinvolte"] for x in impact),
        "controllo_doppio_conteggio": "La somma degli errori incidenti dovrebbe essere 2 volte gli errori pairwise, perché ogni confronto errato coinvolge due terne.",
        "terna_con_piu_errori_incidenti": impact[0]["terna"] if impact else None,
        "migliore_esclusione_loo": loo[0] if loo else None,
        "modelli_individuali_disponibili": sorted(available_optional),
        "avvertenza": "Leave-one-terne-out è una misura descrittiva di influenza sul medesimo test R410, non validazione indipendente. L'accuratezza sui sottoinsiemi usa un denominatore diverso; non interpretare il delta come miglioramento generalizzabile. I campi dei modelli individuali restano null se i relativi ranghi non sono presenti nel CSV di ingresso.",
        "output": ["R418_IMPATTO_TERNE.csv", "R418_LEAVE_ONE_OUT.csv"]
    }
    for filename, data in [("R418_IMPATTO_TERNE.csv", impact), ("R418_LEAVE_ONE_OUT.csv", loo)]:
        with open(folder / filename, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(data[0]) if data else [], delimiter=";")
            if data:
                w.writeheader()
                w.writerows(data)
    (folder / "R418_RAPPORTO.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print("Creati: R418_IMPATTO_TERNE.csv, R418_LEAVE_ONE_OUT.csv, R418_RAPPORTO.json")

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("ERRORE R418:", exc)
        sys.exit(1)

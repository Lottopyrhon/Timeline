#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
R414 - ENSEMBLE PRUDENTE DEI DUE MODELLI MIGLIORI R410.
Non riaddestra e non modifica R408/R409/R410.
Confronta:
1) SEI_SENZA_S_base_6_alpha1 (leader R410: MAE rango 1.8)
2) SEI_SENZA_T_blocchi7_2_alpha10 (co-leader R410: MAE rango 2.0)
3) media 50/50 delle predizioni numeriche;
4) media 50/50 dei ranghi dei due modelli (Borda).
Il test NA 19/12/2026 è lo stesso set già usato per il 77,8%:
ogni risultato ensemble è quindi esplorativo e NON è una nuova validazione.
Uso: py R414_ENSEMBLE_778.py
     py R414_ENSEMBLE_778.py R410_1_VALIDAZIONE_ASU_DETTAGLIO.csv
"""
import csv, json, sys
from pathlib import Path
from datetime import datetime
from collections import defaultdict

M1 = "SEI_SENZA_S_base_6_alpha1"
M2 = "SEI_SENZA_T_blocchi7_2_alpha10"

def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        sample = f.read(8192)
    delim = ";" if sample.count(";") > sample.count(",") else ","
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=delim))

def ranks(values):
    order = sorted(range(len(values)), key=lambda i: values[i])
    out = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i + 1
        while j < len(order) and values[order[j]] == values[order[i]]:
            j += 1
        r = ((i + 1) + j) / 2.0
        for k in range(i, j):
            out[order[k]] = r
        i = j
    return out

def metrics(actual, pred):
    ar, pr = ranks(actual), ranks(pred)
    correct = wrong = ties = 0
    for i in range(len(actual)):
        for j in range(i + 1, len(actual)):
            da, dp = actual[i] - actual[j], pred[i] - pred[j]
            if da == 0 or abs(dp) < 1e-12:
                ties += 1
            elif da * dp > 0:
                correct += 1
            else:
                wrong += 1
    n = len(actual)
    ma, mp = sum(ar)/n, sum(pr)/n
    den = sum((x-ma)**2 for x in ar) * sum((y-mp)**2 for y in pr)
    rho = sum((x-ma)*(y-mp) for x,y in zip(ar,pr)) / den**0.5 if den else None
    mae = sum(abs(x-y) for x,y in zip(ar,pr))/n
    return {"coppie_corrette": correct, "coppie_errate": wrong, "parita": ties,
            "coppie_decise": correct+wrong,
            "accuratezza_pairwise": correct/(correct+wrong) if correct+wrong else None,
            "spearman_rho": rho, "mae_rank": mae}

def main():
    folder = Path(__file__).resolve().parent
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else folder/"R410_1_VALIDAZIONE_ASU_DETTAGLIO.csv"
    if not src.is_absolute():
        src = folder/src
    if not src.is_file():
        raise FileNotFoundError("Manca " + str(src) + "; eseguire prima R410.")
    rows = read_csv(src)
    needed = {"terna", "VS_ASU", "predizione_modello", "modello"}
    if not rows or not needed.issubset(rows[0]):
        raise ValueError("CSV non valido; colonne richieste: " + repr(sorted(needed)))
    by_model = defaultdict(dict)
    actual_by_terna = {}
    for r in rows:
        model, terna = r["modello"].strip(), r["terna"].strip()
        if model not in (M1, M2):
            continue
        if terna in by_model[model]:
            raise ValueError("Duplicato " + model + " " + terna)
        by_model[model][terna] = float(r["predizione_modello"])
        actual = float(r["VS_ASU"])
        if terna in actual_by_terna and actual_by_terna[terna] != actual:
            raise ValueError("VS_ASU discordante per " + terna)
        actual_by_terna[terna] = actual
    if set(by_model[M1]) != set(by_model[M2]) or len(by_model[M1]) != 10:
        raise ValueError("Servono le stesse 10 terne per entrambi i modelli")
    ternas = sorted(by_model[M1])
    actual = [actual_by_terna[t] for t in ternas]
    p1 = [by_model[M1][t] for t in ternas]
    p2 = [by_model[M2][t] for t in ternas]
    r1, r2 = ranks(p1), ranks(p2)
    raw_avg = [(a+b)/2 for a,b in zip(p1,p2)]
    borda = [(a+b)/2 for a,b in zip(r1,r2)]
    model_rows = []
    for i,t in enumerate(ternas):
        model_rows.append({
            "terna": t, "VS_ASU": actual[i],
            "pred_senza_S_base_6": p1[i], "rango_modello_1": r1[i],
            "pred_senza_T_blocchi7_2": p2[i], "rango_modello_2": r2[i],
            "media_predizioni_50_50": raw_avg[i],
            "media_ranghi_Borda_50_50": borda[i],
            "rango_ASU": ranks(actual)[i],
        })
    result = {
        "motore": "R414_ENSEMBLE_778",
        "esecuzione": datetime.now().isoformat(timespec="seconds"),
        "casi": len(ternas),
        "metodo": "media 50/50 fissata a priori; nessun peso ottimizzato sul test",
        "metriche": {
            M1: metrics(actual,p1),
            M2: metrics(actual,p2),
            "ENSEMBLE_MEDIA_PREDIZIONI_50_50": metrics(actual,raw_avg),
            "ENSEMBLE_BORDA_RANGHI_50_50": metrics(actual,borda),
        },
        "cautela": "Audit esplorativo sullo stesso gruppo NA 19/12/2026 già usato in R410. Un eventuale miglioramento non è una validazione indipendente e non misura la ricostruzione della formula originale.",
        "csv": "R414_CONFRONTO_ENSEMBLE.csv",
    }
    outcsv = folder/"R414_CONFRONTO_ENSEMBLE.csv"
    with open(outcsv,"w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(model_rows[0]),delimiter=";")
        w.writeheader();w.writerows(model_rows)
    (folder/"R414_RAPPORTO_ENSEMBLE.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(result,ensure_ascii=False,indent=2))
    print("Creati:",outcsv.name,"e R414_RAPPORTO_ENSEMBLE.json")

if __name__ == "__main__":
    try: main()
    except Exception as e:
        print("ERRORE R414:",e)
        sys.exit(1)

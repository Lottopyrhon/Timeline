#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
R416 - AUDIT MIRATO DEGLI ERRORI DELL'ENSEMBLE R410.
Legge R414_CONFRONTO_ENSEMBLE.csv e, se presente, R415_COPPIE_ENSEMBLE.csv.
Non riaddestra, non corregge i punteggi e non modifica R408/R409/R410/R414/R415.

Analisi:
- ranking ASU, dei due modelli e dell'ensemble;
- errori pairwise e coinvolgimento di ciascuna terna;
- confronto errori recuperati/persi dai due modelli;
- coppie di numeri condivise tra terne e accuratezza per sovrapposizione;
- residui di rango per individuare terne sistematicamente sovra/sottostimate;
- diagnostica specifica del cluster 34-41, senza assumere che sia la causa.

Uso:
  py R416_AUDIT_MIRATO_ENSEMBLE.py
  py R416_AUDIT_MIRATO_ENSEMBLE.py R414_CONFRONTO_ENSEMBLE.csv

Output:
  R416_TERNE_DIAGNOSTICA.csv
  R416_COPPIE_ERRORI.csv
  R416_SOVRAPPOSIZIONI.csv
  R416_RAPPORTO.json

NOTA: tutte le statistiche sono descrittive del piccolo gruppo NA 19/12/2026
già usato in R410. Non costituiscono validazione indipendente né formula V.S.
"""
import csv
import json
import sys
from pathlib import Path
from datetime import datetime
from collections import defaultdict, Counter
from itertools import combinations

M1 = "pred_senza_S_base_6"
M2 = "pred_senza_T_blocchi7_2"
BLEND = "media_predizioni_50_50"
EPS = 1e-10

def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        sample = f.read(8192)
    delim = ";" if sample.count(";") >= sample.count(",") else ","
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=delim))

def ranks(values):
    order = sorted(range(len(values)), key=lambda i: values[i])
    out = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i + 1
        while j < len(order) and abs(values[order[j]] - values[order[i]]) < EPS:
            j += 1
        rank = ((i + 1) + j) / 2.0
        for k in range(i, j):
            out[order[k]] = rank
        i = j
    return out

def parse_terna(s):
    vals = [int(x) for x in s.strip().replace("/", "-").replace(",", "-").split("-") if x.strip()]
    if len(vals) != 3 or len(set(vals)) != 3 or any(x < 1 or x > 90 for x in vals):
        raise ValueError("Terna non valida: " + repr(s))
    return tuple(sorted(vals))

def pair_status(actual_delta, pred_delta):
    if abs(actual_delta) < EPS or abs(pred_delta) < EPS:
        return "PARITA"
    return "CORRETTA" if actual_delta * pred_delta > 0 else "ERRATA"

def write_csv(path, rows):
    if not rows:
        return
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), delimiter=";")
        w.writeheader()
        w.writerows(rows)

def main():
    folder = Path(__file__).resolve().parent
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else folder / "R414_CONFRONTO_ENSEMBLE.csv"
    if not src.is_absolute():
        src = folder / src
    if not src.is_file():
        raise FileNotFoundError("Manca " + str(src) + "; eseguire prima R414.")

    rows = read_csv(src)
    required = {"terna", "VS_ASU", M1, M2}
    if not rows or not required.issubset(rows[0]):
        raise ValueError("CSV non valido. Colonne richieste: " + ", ".join(sorted(required)))

    clean = []
    seen = set()
    for r in rows:
        t = r["terna"].strip()
        if t in seen:
            raise ValueError("Terna duplicata: " + t)
        seen.add(t)
        clean.append({"terna": t, "nums": parse_terna(t),
                      "actual": float(r["VS_ASU"]),
                      "p1": float(r[M1]), "p2": float(r[M2])})
    clean.sort(key=lambda x: x["terna"])
    if len(clean) < 3:
        raise ValueError("Servono almeno tre terne.")
    actual = [x["actual"] for x in clean]
    p1 = [x["p1"] for x in clean]
    p2 = [x["p2"] for x in clean]
    blend = [(a+b)/2 for a,b in zip(p1,p2)]
    ra, r1, r2, rb = map(ranks, (actual,p1,p2,blend))

    per_terna = []
    for i,x in enumerate(clean):
        per_terna.append({
            "terna": x["terna"], "VS_ASU": x["actual"],
            "rango_ASU": ra[i],
            "rango_senza_S": r1[i], "errore_rango_senza_S": round(r1[i]-ra[i], 4),
            "rango_senza_T2": r2[i], "errore_rango_senza_T2": round(r2[i]-ra[i], 4),
            "rango_ensemble": rb[i], "errore_rango_ensemble": round(rb[i]-ra[i], 4),
            "errore_assoluto_ensemble": round(abs(rb[i]-ra[i]), 4),
            "coppie_errate_ensemble": 0, "coppie_corrette_ensemble": 0,
            "coppie_errate_S": 0, "coppie_errate_T2": 0,
            "numeri": "-".join(f"{n:02d}" for n in x["nums"]),
        })

    pair_rows = []
    overlap_stats = defaultdict(lambda: {"coppie":0,"corrette":0,"errate":0,"parita":0})
    common_pair_stats = defaultdict(lambda: {"coppie":0,"corrette":0,"errate":0})
    error_num_count = Counter()
    error_shared_pair_count = Counter()
    recovered = lost = both_wrong = both_right = 0

    for i in range(len(clean)):
        for j in range(i+1, len(clean)):
            a,b = clean[i],clean[j]
            da = a["actual"]-b["actual"]
            d1 = a["p1"]-b["p1"]
            d2 = a["p2"]-b["p2"]
            db = (d1+d2)/2
            s1,s2,sb = pair_status(da,d1),pair_status(da,d2),pair_status(da,db)
            shared = sorted(set(a["nums"]) & set(b["nums"]))
            overlap = len(shared)
            st = overlap_stats[overlap]
            st["coppie"] += 1
            st[{"CORRETTA":"corrette","ERRATA":"errate","PARITA":"parita"}[sb]] += 1
            if s1=="ERRATA": per_terna[i]["coppie_errate_S"]+=1; per_terna[j]["coppie_errate_S"]+=1
            if s2=="ERRATA": per_terna[i]["coppie_errate_T2"]+=1; per_terna[j]["coppie_errate_T2"]+=1
            if sb=="ERRATA":
                per_terna[i]["coppie_errate_ensemble"]+=1
                per_terna[j]["coppie_errate_ensemble"]+=1
                for n in set(a["nums"]) | set(b["nums"]):
                    error_num_count[n] += 1
                if overlap == 2:
                    error_shared_pair_count[tuple(shared)] += 1
            elif sb=="CORRETTA":
                per_terna[i]["coppie_corrette_ensemble"]+=1
                per_terna[j]["coppie_corrette_ensemble"]+=1
            if overlap == 2:
                key = tuple(shared)
                common_pair_stats[key]["coppie"] += 1
                common_pair_stats[key]["corrette" if sb=="CORRETTA" else "errate"] += 1
            if sb=="CORRETTA" and (s1!="CORRETTA" or s2!="CORRETTA"): recovered += 1
            if sb!="CORRETTA" and (s1=="CORRETTA" or s2=="CORRETTA"): lost += 1
            if s1=="ERRATA" and s2=="ERRATA": both_wrong += 1
            if s1=="CORRETTA" and s2=="CORRETTA": both_right += 1
            pair_rows.append({
                "terna_A":a["terna"],"terna_B":b["terna"],
                "verso_ASU":"A>B" if da>0 else ("A<B" if da<0 else "="),
                "ensemble":"CORRETTA" if sb=="CORRETTA" else ("ERRATA" if sb=="ERRATA" else "PARITA"),
                "modello_senza_S":s1,"modello_senza_T2":s2,
                "numeri_condivisi":"-".join(f"{n:02d}" for n in shared) if shared else "",
                "numeri_comuni":overlap,"margine_ASU":round(abs(da),6),
                "margine_ensemble":round(abs(db),10),
                "tipo":("RECUPERATA" if sb=="CORRETTA" and (s1!="CORRETTA" or s2!="CORRETTA") else
                        ("PERSA" if sb!="CORRETTA" and (s1=="CORRETTA" or s2=="CORRETTA") else
                         ("DOPPIO_ERRORE" if sb=="ERRATA" and s1=="ERRATA" and s2=="ERRATA" else "NESSUNO")))
            })

    overlap_rows=[]
    for k in sorted(overlap_stats):
        s=overlap_stats[k]
        decided=s["corrette"]+s["errate"]
        overlap_rows.append({"numeri_condivisi":k,"coppie":s["coppie"],
            "corrette":s["corrette"],"errate":s["errate"],"parita":s["parita"],
            "accuratezza_pairwise":round(s["corrette"]/decided,6) if decided else None})
    shared_rows=[]
    for pair,s in sorted(common_pair_stats.items(),key=lambda z:(-z[1]["errate"],z[0])):
        decided=s["corrette"]+s["errate"]
        shared_rows.append({"coppia_numeri":"-".join(f"{n:02d}" for n in pair),
            "confronti":s["coppie"],"corrette":s["corrette"],"errate":s["errate"],
            "accuratezza":round(s["corrette"]/decided,6) if decided else None})

    # Diagnostica del cluster 34-41, soltanto se esiste nel campione.
    cluster = [x for x in clean if {34,41}.issubset(set(x["nums"]))]
    cluster_names = {x["terna"] for x in cluster}
    cluster_pairs = [p for p in pair_rows if p["terna_A"] in cluster_names and p["terna_B"] in cluster_names]
    cluster_errors = sum(p["ensemble"]=="ERRATA" for p in cluster_pairs)
    cluster_total = len(cluster_pairs)

    wrong_pairs = [p for p in pair_rows if p["ensemble"]=="ERRATA"]
    wrong_pairs.sort(key=lambda p:(-float(p["margine_ASU"]),p["terna_A"],p["terna_B"]))
    report = {
        "motore":"R416_AUDIT_MIRATO_ENSEMBLE",
        "esecuzione":datetime.now().isoformat(timespec="seconds"),
        "sorgente":src.name,"casi":len(clean),"coppie":len(pair_rows),
        "ensemble_50_50":{"corrette":sum(p["ensemble"]=="CORRETTA" for p in pair_rows),
                          "errate":len(wrong_pairs),
                          "parita":sum(p["ensemble"]=="PARITA" for p in pair_rows)},
        "diagnostica_modelli":{"coppie_recuperate_rispetto_ad_almeno_un_modello":recovered,
                               "coppie_perse_rispetto_ad_almeno_un_modello":lost,
                               "entrambi_modelli_errati":both_wrong,
                               "entrambi_modelli_corretti":both_right},
        "cluster_34_41":{"terne":len(cluster),"coppie_interne":cluster_total,
                         "errori_ensemble":cluster_errors,
                         "accuratezza":round((cluster_total-cluster_errors)/cluster_total,6) if cluster_total else None,
                         "interpretazione":"descrittiva; non prova causalita'"},
        "sovrapposizione_terne":overlap_rows,
        "coppie_di_numeri_condivise":shared_rows,
        "numeri_presenti_nelle_coppie_errate":{f"{k:02d}":v for k,v in error_num_count.most_common()},
        "nota":"Analisi descrittiva su 10 terne dello stesso gruppo NA 19/12/2026 gia' usato in R410. Nessuna correzione addestrata; nessuna validazione indipendente; non misura la formula V.S. originale.",
        "output":["R416_TERNE_DIAGNOSTICA.csv","R416_COPPIE_ERRORI.csv","R416_SOVRAPPOSIZIONI.csv"]
    }
    write_csv(folder/"R416_TERNE_DIAGNOSTICA.csv",per_terna)
    write_csv(folder/"R416_COPPIE_ERRORI.csv",wrong_pairs)
    combined_overlap = [
        {"tipo":"NUMERI_COMUNI_TRA_TERNE","chiave":str(r["numeri_condivisi"]),
         "confronti":r["coppie"],"corrette":r["corrette"],"errate":r["errate"],
         "parita":r["parita"],"accuratezza":r["accuratezza_pairwise"]}
        for r in overlap_rows
    ] + [
        {"tipo":"COPPIA_NUMERI_CONDIVISA","chiave":r["coppia_numeri"],
         "confronti":r["confronti"],"corrette":r["corrette"],"errate":r["errate"],
         "parita":"","accuratezza":r["accuratezza"]}
        for r in shared_rows
    ]
    write_csv(folder/"R416_SOVRAPPOSIZIONI.csv",combined_overlap)
    (folder/"R416_RAPPORTO.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False,indent=2))
    print("Creati: R416_TERNE_DIAGNOSTICA.csv, R416_COPPIE_ERRORI.csv, R416_SOVRAPPOSIZIONI.csv, R416_RAPPORTO.json")

if __name__=="__main__":
    try:
        main()
    except Exception as e:
        print("ERRORE R416:",e)
        sys.exit(1)

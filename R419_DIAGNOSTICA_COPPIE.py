#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
R419 - DIAGNOSTICA DELLE 9 COPPIE ERRATE DELL'ENSEMBLE R410.
Input: R414_CONFRONTO_ENSEMBLE.csv
Esamina le predizioni numeriche dei due modelli, senza riaddestrare.
Produce:
- R419_COPPIE_ERRATE_DETTAGLIO.csv
- R419_TERNE_IMPATTO.csv
- R419_RAPPORTO.json
Uso: py R419_DIAGNOSTICA_COPPIE.py
     py R419_DIAGNOSTICA_COPPIE.py R414_CONFRONTO_ENSEMBLE.csv
"""
import csv, json, sys
from pathlib import Path
from datetime import datetime
from itertools import combinations

M1 = "pred_senza_S_base_6"
M2 = "pred_senza_T_blocchi7_2"
BLEND = "media_predizioni_50_50"

def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        sample = f.read(8192)
    delim = ";" if sample.count(";") > sample.count(",") else ","
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=delim))

def status(actual_delta, pred_delta):
    if abs(actual_delta) < 1e-12 or abs(pred_delta) < 1e-12:
        return "PARITA"
    return "CORRETTA" if actual_delta * pred_delta > 0 else "ERRATA"

def write_csv(path, rows):
    if not rows: return
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), delimiter=";")
        w.writeheader(); w.writerows(rows)

def main():
    folder = Path(__file__).resolve().parent
    src = Path(sys.argv[1]) if len(sys.argv)>1 else folder/"R414_CONFRONTO_ENSEMBLE.csv"
    if not src.is_absolute(): src = folder/src
    if not src.is_file(): raise FileNotFoundError("Manca "+str(src))
    rows = read_csv(src)
    needed = {"terna","VS_ASU",M1,M2,BLEND}
    if not rows or not needed.issubset(rows[0]):
        raise ValueError("Colonne richieste: "+", ".join(sorted(needed)))
    data=[]
    for r in rows:
        data.append({"terna":r["terna"],"vs":float(r["VS_ASU"]),
                     "p1":float(r[M1]),"p2":float(r[M2]),"blend":float(r[BLEND])})
    pairs=[]
    impact={x["terna"]:{"terna":x["terna"],"VS_ASU":x["vs"],"pred_modello_senza_S":x["p1"],
                        "pred_modello_senza_T2":x["p2"],"pred_ensemble":x["blend"],
                        "coppie_errate_ensemble":0,"coppie_errate_modello_1":0,
                        "coppie_errate_modello_2":0} for x in data}
    for a,b in combinations(data,2):
        da=a["vs"]-b["vs"]
        s1=status(da,a["p1"]-b["p1"])
        s2=status(da,a["p2"]-b["p2"])
        sb=status(da,a["blend"]-b["blend"])
        if s1=="ERRATA":
            impact[a["terna"]]["coppie_errate_modello_1"]+=1
            impact[b["terna"]]["coppie_errate_modello_1"]+=1
        if s2=="ERRATA":
            impact[a["terna"]]["coppie_errate_modello_2"]+=1
            impact[b["terna"]]["coppie_errate_modello_2"]+=1
        if sb=="ERRATA":
            impact[a["terna"]]["coppie_errate_ensemble"]+=1
            impact[b["terna"]]["coppie_errate_ensemble"]+=1
            pairs.append({
                "terna_A":a["terna"],"terna_B":b["terna"],
                "VS_ASU_A":a["vs"],"VS_ASU_B":b["vs"],
                "gap_VS_ASU_A_meno_B":round(da,8),
                "pred_S_A":a["p1"],"pred_S_B":b["p1"],
                "gap_pred_S_A_meno_B":round(a["p1"]-b["p1"],10),
                "esito_modello_S":s1,
                "pred_T2_A":a["p2"],"pred_T2_B":b["p2"],
                "gap_pred_T2_A_meno_B":round(a["p2"]-b["p2"],10),
                "esito_modello_T2":s2,
                "pred_ensemble_A":a["blend"],"pred_ensemble_B":b["blend"],
                "gap_ensemble_A_meno_B":round(a["blend"]-b["blend"],10),
                "esito_ensemble":sb,
                "entrambi_modelli_errati":s1=="ERRATA" and s2=="ERRATA",
                "un_modello_corretto":(s1=="CORRETTA") != (s2=="CORRETTA")
            })
    pairs.sort(key=lambda x:abs(x["gap_VS_ASU_A_meno_B"]),reverse=True)
    impact_rows=sorted(impact.values(),key=lambda x:(-x["coppie_errate_ensemble"],x["terna"]))
    report={
        "motore":"R419_DIAGNOSTICA_COPPIE",
        "esecuzione":datetime.now().isoformat(timespec="seconds"),
        "sorgente":src.name,"terne":len(data),"coppie_totali":len(data)*(len(data)-1)//2,
        "coppie_errate_ensemble":len(pairs),
        "errori_ensemble_con_entrambi_modelli_errati":sum(x["entrambi_modelli_errati"] for x in pairs),
        "errori_ensemble_con_un_modello_corretto":sum(x["un_modello_corretto"] for x in pairs),
        "coppie_errate_dettaglio":pairs,
        "avvertenza":"Diagnostica descrittiva sullo stesso test R410; non è una validazione indipendente e non misura la formula V.S. originale.",
        "output":["R419_COPPIE_ERRATE_DETTAGLIO.csv","R419_TERNE_IMPATTO.csv"]
    }
    write_csv(folder/"R419_COPPIE_ERRATE_DETTAGLIO.csv",pairs)
    write_csv(folder/"R419_TERNE_IMPATTO.csv",impact_rows)
    (folder/"R419_RAPPORTO.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False,indent=2))
    print("Creati: R419_COPPIE_ERRATE_DETTAGLIO.csv, R419_TERNE_IMPATTO.csv, R419_RAPPORTO.json")

if __name__=="__main__":
    try: main()
    except Exception as e:
        print("ERRORE R419:",e); sys.exit(1)

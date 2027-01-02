#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
R420 - AUDIT FEATURE DELLE COPPIE R410.
Unisce R417_FEATURE_TERNE.csv (feature descrittive) e
R414_CONFRONTO_ENSEMBLE.csv (predizioni dei due modelli).
Non addestra, non cambia pesi e non modifica R408/R409/R410/R414.
Misura quali feature distinguono l'ordine VS nelle 45 coppie e, in particolare,
nelle 9 coppie sbagliate dall'ensemble. Campione piccolo: analisi esplorativa.
Uso: py R420_AUDIT_FEATURE_ERRORI.py
Output:
- R420_FEATURE_COPPIE.csv
- R420_CLASSIFICA_FEATURE.json
- R420_ERRORI_CON_FEATURE.csv
"""
import csv, json, sys
from pathlib import Path
from datetime import datetime
from itertools import combinations
from math import isnan

def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        sample=f.read(8192)
    delim=";" if sample.count(";")>sample.count(",") else ","
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f,delimiter=delim))

def write_csv(path, rows):
    if not rows:return
    with open(path,"w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),delimiter=";")
        w.writeheader();w.writerows(rows)

def sign(x,eps=1e-12):
    return 0 if abs(x)<eps else (1 if x>0 else -1)

def main():
    folder=Path(__file__).resolve().parent
    pfeat=Path(sys.argv[1]) if len(sys.argv)>1 else folder/"R417_FEATURE_TERNE.csv"
    pmod=Path(sys.argv[2]) if len(sys.argv)>2 else folder/"R414_CONFRONTO_ENSEMBLE.csv"
    if not pfeat.is_absolute():pfeat=folder/pfeat
    if not pmod.is_absolute():pmod=folder/pmod
    if not pfeat.is_file():raise FileNotFoundError("Manca "+str(pfeat))
    if not pmod.is_file():raise FileNotFoundError("Manca "+str(pmod))
    fr=read_csv(pfeat); mr=read_csv(pmod)
    if not fr or not mr:raise ValueError("Uno dei CSV è vuoto")
    if not {"terna","VS_ASU"}.issubset(fr[0]):raise ValueError("R417 deve contenere terna e VS_ASU")
    if not {"terna","VS_ASU","pred_senza_S_base_6","pred_senza_T_blocchi7_2","media_predizioni_50_50"}.issubset(mr[0]):
        raise ValueError("R414 non contiene le colonne previste")
    fmap={r["terna"].strip():r for r in fr}
    mdata={r["terna"].strip():r for r in mr}
    keys=sorted(set(fmap)&set(mdata))
    if len(keys)<3:raise ValueError("Meno di tre terne comuni fra R417 e R414")
    data=[]
    for t in keys:
        f,m=fmap[t],mdata[t]
        vs=float(m["VS_ASU"])
        if abs(vs-float(f["VS_ASU"]))>1e-8:raise ValueError("VS discordante per "+t)
        d={"terna":t,"vs":vs,"pS":float(m["pred_senza_S_base_6"]),
           "pT2":float(m["pred_senza_T_blocchi7_2"]),
           "blend":float(m["media_predizioni_50_50"]),"features":{}}
        for col,val in f.items():
            if col in ("terna","VS_ASU","rango_ASU","rango_ensemble","errore_rango_ensemble",
                       "errore_assoluto_ensemble","coppie_errate_ensemble"):
                continue
            try:
                x=float(val)
                if x==x and abs(x)!=float("inf"):d["features"][col]=x
            except (ValueError,TypeError):pass
        data.append(d)
    common=set(data[0]["features"])
    for d in data[1:]:common &= set(d["features"])
    feature_names=sorted(common)
    pair_rows=[]; stats={k:{"correct":0,"wrong":0,"ties":0,"error_pairs_correct":0,"error_pairs_wrong":0,"error_pairs_ties":0} for k in feature_names}
    for a,b in combinations(data,2):
        actual=sign(a["vs"]-b["vs"])
        sblend=sign(a["blend"]-b["blend"])
        sS=sign(a["pS"]-b["pS"]);sT=sign(a["pT2"]-b["pT2"])
        wrong=(actual!=0 and sblend!=0 and actual*sblend<0)
        row={"terna_A":a["terna"],"terna_B":b["terna"],"esito_ensemble":"ERRATA" if wrong else ("CORRETTA" if actual*sblend>0 else "PARITA"),
             "esito_S":"ERRATA" if actual*sS<0 else ("CORRETTA" if actual*sS>0 else "PARITA"),
             "esito_T2":"ERRATA" if actual*sT<0 else ("CORRETTA" if actual*sT>0 else "PARITA"),
             "gap_VS_A_meno_B":a["vs"]-b["vs"],"gap_ensemble_A_meno_B":a["blend"]-b["blend"]}
        for k in feature_names:
            delta=a["features"][k]-b["features"][k]
            row["delta_"+k]=delta
            sd=sign(delta)
            if actual==0 or sd==0:stats[k]["ties"]+=1
            elif actual*sd>0:stats[k]["correct"]+=1
            else:stats[k]["wrong"]+=1
            if wrong:
                if actual==0 or sd==0:stats[k]["error_pairs_ties"]+=1
                elif actual*sd>0:stats[k]["error_pairs_correct"]+=1
                else:stats[k]["error_pairs_wrong"]+=1
        pair_rows.append(row)
    ranking=[]
    for k,s in stats.items():
        decided=s["correct"]+s["wrong"]
        errdec=s["error_pairs_correct"]+s["error_pairs_wrong"]
        acc=s["correct"]/decided if decided else None
        # orientation-free diagnostic: a feature may predict VS in either direction
        best=max(acc,1-acc) if acc is not None else None
        ranking.append({"feature":k,"coppie_decise":decided,"coppie_parita":s["ties"],
                        "accuratezza_direzione_diretta":acc,
                        "accuratezza_migliore_direzione":best,
                        "coppie_errate_ensemble_decise":errdec,
                        "feature_ordine_corretto_nelle_9_errate":s["error_pairs_correct"],
                        "feature_ordine_invertito_nelle_9_errate":s["error_pairs_wrong"],
                        "feature_parita_nelle_9_errate":s["error_pairs_ties"]})
    ranking.sort(key=lambda x:(-(x["accuratezza_migliore_direzione"] or 0),
                               -x["feature_ordine_corretto_nelle_9_errate"],x["feature"]))
    error_rows=[r for r in pair_rows if r["esito_ensemble"]=="ERRATA"]
    report={"motore":"R420_AUDIT_FEATURE_ERRORI","esecuzione":datetime.now().isoformat(timespec="seconds"),
            "terne_comuni":len(data),"coppie_analizzate":len(pair_rows),
            "coppie_errate_ensemble":len(error_rows),"feature_numeriche_comuni":feature_names,
            "classifica_feature":ranking,
            "interpretazione":"Le accuratezze delle singole feature sono descrittive e calcolate sullo stesso piccolo gruppo. La direzione migliore è scelta a posteriori: non è una regola predittiva validata. Le feature non sono causalità e non vanno inserite nel motore senza test separati.",
            "output":["R420_FEATURE_COPPIE.csv","R420_ERRORI_CON_FEATURE.csv"]}
    write_csv(folder/"R420_FEATURE_COPPIE.csv",pair_rows)
    write_csv(folder/"R420_ERRORI_CON_FEATURE.csv",error_rows)
    (folder/"R420_CLASSIFICA_FEATURE.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False,indent=2))
    print("Creati: R420_FEATURE_COPPIE.csv, R420_ERRORI_CON_FEATURE.csv, R420_CLASSIFICA_FEATURE.json")

if __name__=="__main__":
    try:main()
    except Exception as e:
        print("ERRORE R420:",e);sys.exit(1)

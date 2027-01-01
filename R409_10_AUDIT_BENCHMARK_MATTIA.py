#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""R409.10 - controllo esterno su benchmark_mattia_40.csv.

Uso:
 py R409_10_AUDIT_BENCHMARK_MATTIA.py benchmark_mattia_40.csv

Il file contiene V.S. di Mattia, non valori ASU. Il controllo è separato dai
benchmark ASU R409.4/R409.6 e non va confuso con una validazione del V.S. autore.
Verifica soprattutto se la relazione negativa fra peso gruppo e V.S. si ripete
nei diversi blocchi data/ruota. Calcola anche correlazioni descrittive con i
campi numerici e con i sei valori delle sequenze.
"""
import argparse, csv, json, math
from collections import defaultdict
from statistics import mean

def ranks(v):
    order=sorted(range(len(v)),key=lambda i:v[i]); out=[0.0]*len(v); i=0
    while i<len(order):
        j=i+1
        while j<len(order) and v[order[j]]==v[order[i]]: j+=1
        r=((i+1)+j)/2
        for k in order[i:j]: out[k]=r
        i=j
    n=len(v)
    return [(x-1)/(n-1) if n>1 else .5 for x in out]

def rho(x,y):
    if len(x)<3: return None
    a,b=ranks(x),ranks(y); ma,mb=mean(a),mean(b)
    da=[z-ma for z in a]; db=[z-mb for z in b]
    den=math.sqrt(sum(z*z for z in da)*sum(z*z for z in db))
    return round(sum(i*j for i,j in zip(da,db))/den,4) if den else None

def seq(s):
    try: return [float(x) for x in s.split("-")]
    except Exception: return []

def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument("csv_file"); a=ap.parse_args()
    rows=[]
    with open(a.csv_file,encoding="utf-8-sig",newline="") as f:
        for r in csv.DictReader(f):
            try:
                z=dict(r); z["vs"]=float(r["vs_mattia"]); z["peso"]=float(r["peso_gruppo"])
                z["ritardo_ambo"]=float(r["ritardo_ambo"]); z["ritardo_tutte"]=float(r["ritardo_tutte"])
                z["blocchi"]=seq(r["blocchi_coperti"]); z["uscite"]=seq(r["somma_uscite"])
                z["rip1"]=seq(r["rip_gruppo_1"]); z["rip2"]=seq(r["rip_gruppo_2"])
                rows.append(z)
            except (ValueError,KeyError): continue
    if not rows: raise ValueError("Nessuna riga valida nel benchmark")
    fields=["peso_gruppo","ritardo_ambo","ritardo_tutte"]
    correlations={}
    for field in fields:
        correlations[field]=rho([r["peso"] if field=="peso_gruppo" else float(r[field]) for r in rows],[r["vs"] for r in rows])
    seq_corr={}
    for name in ["blocchi","uscite","rip1","rip2"]:
        for j in range(6 if name in ("blocchi","uscite") else 3):
            seq_corr[f"{name}_{j+1}"]=rho([r[name][j] for r in rows if len(r[name])>j],[r["vs"] for r in rows if len(r[name])>j])
    groups=defaultdict(list)
    for r in rows: groups[(r["data"],r["ruota"])].append(r)
    by_group=[]
    for (date,wheel),g in sorted(groups.items()):
        by_group.append({"data":date,"ruota":wheel,"n":len(g),
          "rho_peso_vs":rho([r["peso"] for r in g],[r["vs"] for r in g]),
          "rho_blocco6_vs":rho([r["blocchi"][5] for r in g if len(r["blocchi"])>5],[r["vs"] for r in g if len(r["blocchi"])>5]),
          "rho_uscita6_vs":rho([r["uscite"][5] for r in g if len(r["uscite"])>5],[r["vs"] for r in g if len(r["uscite"])>5])})
    report={"motore":"R409_10_AUDIT_BENCHMARK_MATTIA","casi":len(rows),
      "gruppi_data_ruota":len(groups),"rho_globale_vs":correlations,
      "rho_sequenze_vs":seq_corr,"risultati_per_gruppo":by_group,
      "avvertenze":["V.S. di Mattia, non V.S. ASU: fonte distinta e potenzialmente diversa.",
      "Correlazioni descrittive; gruppi di dieci casi circa e campione selezionato.",
      "Non si applica il modello R409.8 e non si stima il V.S. originale.",
      "Un segno coerente sul peso è un controllo di robustezza, non prova della formula."],
      "R408_modificato":False}
    with open("R409_10_AUDIT_MATTIA.json","w",encoding="utf-8") as f: json.dump(report,f,ensure_ascii=False,indent=2)
    print(json.dumps(report,ensure_ascii=False,indent=2))
    print("Creato: R409_10_AUDIT_MATTIA.json")

if __name__=="__main__": main()

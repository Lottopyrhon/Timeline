#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
R415 - DIAGNOSTICA COPPIE E SENSIBILITA' DELLA MEDIA R414.
Legge R414_CONFRONTO_ENSEMBLE.csv; non riaddestra.
- elenca tutte le 45 coppie e identifica quelle corrette/errate per i modelli e blend 50/50;
- misura la sensibilita' al peso w: pred = w*M1 + (1-w)*M2;
- cerca intervalli di peso con accuratezza pari o superiore a 80%.
ATTENZIONE: il peso migliore e' una diagnostica sullo stesso test R410,
non una stima generalizzabile e non va presentato come validazione esterna.
Uso: py R415_DIAGNOSTICA_ENSEMBLE.py
"""
import csv, json, sys
from pathlib import Path
from datetime import datetime

def read_csv(path):
    with open(path,encoding="utf-8-sig",newline="") as f:
        sample=f.read(8192)
    delim=";" if sample.count(";")>sample.count(",") else ","
    with open(path,encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f,delimiter=delim))

def rank(values):
    order=sorted(range(len(values)),key=lambda i:values[i])
    out=[0.0]*len(values); i=0
    while i<len(order):
        j=i+1
        while j<len(order) and values[order[j]]==values[order[i]]: j+=1
        r=((i+1)+j)/2
        for k in range(i,j): out[order[k]]=r
        i=j
    return out

def evaluate(actual,pred):
    good=bad=tie=0
    for i in range(len(actual)):
        for j in range(i+1,len(actual)):
            da=actual[i]-actual[j]; dp=pred[i]-pred[j]
            if da==0 or abs(dp)<1e-10: tie+=1
            elif da*dp>0: good+=1
            else: bad+=1
    decided=good+bad
    return good,bad,tie,good/decided if decided else None

def main():
    folder=Path(__file__).resolve().parent
    src=Path(sys.argv[1]) if len(sys.argv)>1 else folder/"R414_CONFRONTO_ENSEMBLE.csv"
    if not src.is_absolute(): src=folder/src
    if not src.is_file(): raise FileNotFoundError("Manca "+str(src)+"; eseguire prima R414.")
    rows=read_csv(src)
    required={"terna","VS_ASU","pred_senza_S_base_6","pred_senza_T_blocchi7_2"}
    if not rows or not required.issubset(rows[0]): raise ValueError("CSV R414 con colonne non valide")
    rows=sorted(rows,key=lambda r:r["terna"])
    names=[r["terna"] for r in rows]
    actual=[float(r["VS_ASU"]) for r in rows]
    p1=[float(r["pred_senza_S_base_6"]) for r in rows]
    p2=[float(r["pred_senza_T_blocchi7_2"]) for r in rows]
    base1=evaluate(actual,p1); base2=evaluate(actual,p2)
    blend=[(a+b)/2 for a,b in zip(p1,p2)]
    base50=evaluate(actual,blend)
    pairs=[]
    for i in range(len(rows)):
        for j in range(i+1,len(rows)):
            da=actual[i]-actual[j]
            d1=p1[i]-p1[j]; d2=p2[i]-p2[j]; db=blend[i]-blend[j]
            def status(d):
                return "PARITA" if abs(d)<1e-10 or da==0 else ("CORRETTA" if da*d>0 else "ERRATA")
            s1,s2,sb=status(d1),status(d2),status(db)
            pairs.append({"terna_A":names[i],"terna_B":names[j],
                "verso_ASU":"A>B" if da>0 else ("A<B" if da<0 else "="),
                "modello_senza_S":s1,"modello_senza_T2":s2,"media_50_50":sb,
                "guadagno_50_50": "RECUPERATA" if sb=="CORRETTA" and s1!="CORRETTA" and s2!="CORRETTA" else
                    ("PERSA" if sb!="CORRETTA" and (s1=="CORRETTA" or s2=="CORRETTA") else "NESSUNO"),
                "margine_ASU":abs(da),"margine_media":abs(db)})
    sweep=[]
    for k in range(101):
        w=k/100
        pred=[w*a+(1-w)*b for a,b in zip(p1,p2)]
        g,b,t,acc=evaluate(actual,pred)
        sweep.append({"peso_modello_senza_S":round(w,2),"peso_modello_senza_T2":round(1-w,2),
                      "corrette":g,"errate":b,"parita":t,"decise":g+b,
                      "accuratezza":acc})
    best=max(sweep,key=lambda x:(x["accuratezza"] if x["accuratezza"] is not None else -1,
                                 -x["parita"],-abs(x["peso_modello_senza_S"]-0.5)))
    best_acc=best["accuratezza"]
    best_weights=[x for x in sweep if x["accuratezza"]==best_acc]
    report={"motore":"R415_DIAGNOSTICA_ENSEMBLE","esecuzione":datetime.now().isoformat(timespec="seconds"),
      "casi":len(rows),"coppie":len(pairs),
      "baseline":{"senza_S_base_6":{"corrette":base1[0],"errate":base1[1],"parita":base1[2],"accuratezza":base1[3]},
        "senza_T_blocchi7_2":{"corrette":base2[0],"errate":base2[1],"parita":base2[2],"accuratezza":base2[3]},
        "media_50_50":{"corrette":base50[0],"errate":base50[1],"parita":base50[2],"accuratezza":base50[3]}},
      "miglior_peso_su_questo_test":best,"pesi_a_parita_di_massimo":best_weights,
      "nota":"La scansione dei pesi usa i VS ASU dello stesso gruppo NA 19/12/2026: e' esplorativa e ottimistica per costruzione. Non usare il peso migliore come prestazione validata.",
      "file_coppie":"R415_COPPIE_ENSEMBLE.csv","file_pesi":"R415_SENSIBILITA_PESI.csv"}
    for filename,data in [("R415_COPPIE_ENSEMBLE.csv",pairs),("R415_SENSIBILITA_PESI.csv",sweep)]:
        with open(folder/filename,"w",encoding="utf-8-sig",newline="") as f:
            w=csv.DictWriter(f,fieldnames=list(data[0]),delimiter=";");w.writeheader();w.writerows(data)
    (folder/"R415_RAPPORTO.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False,indent=2))
    print("Creati: R415_COPPIE_ENSEMBLE.csv, R415_SENSIBILITA_PESI.csv, R415_RAPPORTO.json")

if __name__=="__main__":
    try: main()
    except Exception as e:
        print("ERRORE R415:",e);sys.exit(1)

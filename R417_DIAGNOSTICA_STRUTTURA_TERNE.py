#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
R417 - DIAGNOSTICA STRUTTURALE DELLE TERNE E DEI RESIDUI DI RANGO.
Input: R416_TERNE_DIAGNOSTICA.csv
Non modifica modelli, non applica correzioni e non modifica R408/R409/R410.

Analizza:
- valori ordinati a,b,c, somma, media, ampiezza e distanze;
- indicatori di presenza dei numeri 34 e 41;
- associazioni descrittive tra caratteristiche numeriche e errore di rango;
- confronto descrittivo cluster 34-41 / resto del campione.

ATTENZIONE: soltanto 10 terne, tutte dello stesso gruppo già usato in R410.
Correlazioni e differenze sono esplorative, non dimostrano causalità né validano
una correzione. Nessun parametro viene addestrato sui VS.

Uso:
  py R417_DIAGNOSTICA_STRUTTURA_TERNE.py
  py R417_DIAGNOSTICA_STRUTTURA_TERNE.py R416_TERNE_DIAGNOSTICA.csv

Output:
  R417_FEATURE_TERNE.csv
  R417_ASSOCIAZIONI.json
"""
import csv, json, sys, math
from pathlib import Path
from datetime import datetime

def read_csv(path):
    with open(path,encoding="utf-8-sig",newline="") as f:
        sample=f.read(8192)
    delim=";" if sample.count(";")>=sample.count(",") else ","
    with open(path,encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f,delimiter=delim))

def ranks(v):
    order=sorted(range(len(v)),key=lambda i:v[i])
    out=[0.0]*len(v); i=0
    while i<len(order):
        j=i+1
        while j<len(order) and v[order[j]]==v[order[i]]: j+=1
        r=((i+1)+j)/2
        for k in range(i,j): out[order[k]]=r
        i=j
    return out

def corr(x,y):
    if len(x)<3: return None
    rx,ry=ranks(x),ranks(y)
    mx=sum(rx)/len(rx); my=sum(ry)/len(ry)
    dx=[z-mx for z in rx]; dy=[z-my for z in ry]
    den=math.sqrt(sum(z*z for z in dx)*sum(z*z for z in dy))
    return sum(a*b for a,b in zip(dx,dy))/den if den else None

def stats(vals):
    if not vals: return {"n":0}
    m=sum(vals)/len(vals)
    return {"n":len(vals),"media":round(m,5),
            "mediana":round(sorted(vals)[len(vals)//2],5) if len(vals)%2 else
                      round((sorted(vals)[len(vals)//2-1]+sorted(vals)[len(vals)//2])/2,5),
            "min":min(vals),"max":max(vals)}

def main():
    folder=Path(__file__).resolve().parent
    src=Path(sys.argv[1]) if len(sys.argv)>1 else folder/"R416_TERNE_DIAGNOSTICA.csv"
    if not src.is_absolute(): src=folder/src
    if not src.is_file(): raise FileNotFoundError("Manca "+str(src)+"; eseguire prima R416.")
    rows=read_csv(src)
    required={"terna","rango_ASU","rango_ensemble","errore_rango_ensemble"}
    if not rows or not required.issubset(rows[0]):
        raise ValueError("CSV R416 non valido; colonne richieste: "+", ".join(sorted(required)))
    features=[]
    for r in rows:
        nums=sorted(int(x) for x in r["terna"].replace("/", "-").replace(",", "-").split("-"))
        if len(nums)!=3: raise ValueError("Terna non valida: "+r["terna"])
        a,b,c=nums
        gaps=sorted([b-a,c-b])
        signed=float(r["errore_rango_ensemble"])
        features.append({
            "terna":r["terna"],"a":a,"b":b,"c":c,
            "somma":a+b+c,"media":(a+b+c)/3,
            "ampiezza":c-a,"gap_piccolo":gaps[0],"gap_grande":gaps[1],
            "gap_ratio":gaps[1]/max(gaps[0],1),
            "presente_34":int(34 in nums),"presente_41":int(41 in nums),
            "contiene_34_41":int(34 in nums and 41 in nums),
            "VS_ASU":float(r["VS_ASU"]),
            "rango_ASU":float(r["rango_ASU"]),
            "rango_ensemble":float(r["rango_ensemble"]),
            "errore_rango_ensemble":signed,
            "errore_assoluto_ensemble":abs(signed),
            "coppie_errate_ensemble":int(float(r.get("coppie_errate_ensemble",0))),
        })
    if len(features)<5: raise ValueError("Campione troppo piccolo per la diagnostica.")
    names=["a","b","c","somma","ampiezza","gap_piccolo","gap_grande","gap_ratio",
           "presente_34","presente_41","contiene_34_41"]
    associations=[]
    y_signed=[x["errore_rango_ensemble"] for x in features]
    y_abs=[x["errore_assoluto_ensemble"] for x in features]
    for name in names:
        x=[float(r[name]) for r in features]
        associations.append({
            "caratteristica":name,
            "spearman_con_errore_firmato":corr(x,y_signed),
            "spearman_con_errore_assoluto":corr(x,y_abs),
            "nota":"descrittiva; n piccolo"
        })
    cluster=[x for x in features if x["contiene_34_41"]]
    other=[x for x in features if not x["contiene_34_41"]]
    report={
        "motore":"R417_DIAGNOSTICA_STRUTTURA_TERNE",
        "esecuzione":datetime.now().isoformat(timespec="seconds"),
        "sorgente":src.name,"casi":len(features),
        "cluster_34_41":{"n":len(cluster),
            "errore_rango_firmato":stats([x["errore_rango_ensemble"] for x in cluster]),
            "errore_rango_assoluto":stats([x["errore_assoluto_ensemble"] for x in cluster]),
            "coppie_errate_aggregate":sum(x["coppie_errate_ensemble"] for x in cluster)},
        "resto_campione":{"n":len(other),
            "errore_rango_firmato":stats([x["errore_rango_ensemble"] for x in other]),
            "errore_rango_assoluto":stats([x["errore_assoluto_ensemble"] for x in other]),
            "coppie_errate_aggregate":sum(x["coppie_errate_ensemble"] for x in other)},
        "associazioni":associations,
        "avvertenza":"n=10, gruppo NA 19/12/2026 già esaminato. Le associazioni non sono prova causale, non sono validazione indipendente e non giustificano correzioni automatiche."
    }
    out=folder/"R417_FEATURE_TERNE.csv"
    with open(out,"w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(features[0]),delimiter=";")
        w.writeheader();w.writerows(features)
    (folder/"R417_ASSOCIAZIONI.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False,indent=2))
    print("Creati: R417_FEATURE_TERNE.csv, R417_ASSOCIAZIONI.json")

if __name__=="__main__":
    try: main()
    except Exception as e:
        print("ERRORE R417:",e);sys.exit(1)

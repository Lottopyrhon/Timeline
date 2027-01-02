#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
R413 - AUDIT FORENSE DEL RISULTATO R410 (77,8%).
Legge R410_1_VALIDAZIONE_ASU_DETTAGLIO.csv già prodotto da R410.
Non riaddestra, non cambia feature, non seleziona parametri.
Produce:
- R413_COPPIE_R410.csv: tutte le 45 coppie per ciascun modello;
- R413_TERNE_R410.csv: errore di rango di ogni terna;
- R413_RAPPORTO.json: riepilogo verificato.
Uso: py R413_AUDIT_778.py
     py R413_AUDIT_778.py R410_1_VALIDAZIONE_ASU_DETTAGLIO.csv
"""
import csv, json, sys
from pathlib import Path
from collections import defaultdict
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

def main():
    folder=Path(__file__).resolve().parent
    src=Path(sys.argv[1]) if len(sys.argv)>1 else folder/"R410_1_VALIDAZIONE_ASU_DETTAGLIO.csv"
    if not src.is_absolute(): src=folder/src
    if not src.is_file(): raise FileNotFoundError("Manca il dettaglio R410: "+str(src)+"; eseguire prima R410_TUTTO_IN_UNO.py")
    rows=read_csv(src)
    required={"terna","VS_ASU","predizione_modello","modello"}
    if not rows or not required.issubset(rows[0]): raise ValueError("CSV R410 non valido; colonne richieste: "+str(sorted(required)))
    groups=defaultdict(list)
    for r in rows: groups[r["modello"]].append(r)
    pair_rows=[]; item_rows=[]; summaries=[]
    for model,rs in sorted(groups.items()):
        # Elimina duplicati accidentali: una riga per terna e modello.
        by_terna={}
        for r in rs:
            k=r["terna"]
            if k in by_terna: raise ValueError(f"Duplicato {model} {k}")
            by_terna[k]=r
        rs=list(by_terna.values())
        if len(rs)!=10: raise ValueError(f"{model}: attese 10 terne, trovate {len(rs)}")
        actual=[float(r["VS_ASU"]) for r in rs]
        pred=[float(r["predizione_modello"]) for r in rs]
        ar,pr=rank(actual),rank(pred)
        correct=wrong=tie=0
        for i in range(len(rs)):
            for j in range(i+1,len(rs)):
                da=actual[i]-actual[j]; dp=pred[i]-pred[j]
                if da==0 or abs(dp)<1e-12: status="PARITA"; tie+=1
                elif da*dp>0: status="CORRETTA"; correct+=1
                else: status="ERRATA"; wrong+=1
                pair_rows.append({"modello":model,"terna_A":rs[i]["terna"],"VS_ASU_A":actual[i],
                  "pred_A":pred[i],"terna_B":rs[j]["terna"],"VS_ASU_B":actual[j],
                  "pred_B":pred[j],"verso_ASU":"A>B" if da>0 else ("A<B" if da<0 else "="),
                  "verso_modello":"A>B" if dp>0 else ("A<B" if dp<0 else "="),
                  "esito":status,"margine_ASU":abs(da),"margine_predizione":abs(dp)})
        for i,r in enumerate(rs):
            item_rows.append({"modello":model,"terna":r["terna"],"VS_ASU":actual[i],
               "predizione":pred[i],"rango_ASU":ar[i],"rango_predetto":pr[i],
               "errore_rango":pr[i]-ar[i],"errore_assoluto_rango":abs(pr[i]-ar[i])})
        summaries.append({"modello":model,"coppie_corrette":correct,"coppie_errate":wrong,
           "parita":tie,"coppie_decise":correct+wrong,
           "accuratezza_pairwise":correct/(correct+wrong) if correct+wrong else None,
           "spearman_rho":sum((a-5.5)*(p-5.5) for a,p in zip(ar,pr))/sum((a-5.5)**2 for a in ar),
           "mae_rank":sum(abs(a-p) for a,p in zip(ar,pr))/10,
           "terne_con_errore_rango_massimo":sorted(
             [{"terna":r["terna"],"errore":abs(pr[i]-ar[i])} for i,r in enumerate(rs)],
             key=lambda x:x["errore"],reverse=True)[:3]})
    for name,data in [("R413_COPPIE_R410.csv",pair_rows),("R413_TERNE_R410.csv",item_rows)]:
        with open(folder/name,"w",encoding="utf-8-sig",newline="") as f:
            w=csv.DictWriter(f,fieldnames=list(data[0]),delimiter=";");w.writeheader();w.writerows(data)
    report={"motore":"R413_AUDIT_778","origine":str(src.name),
      "esecuzione":datetime.now().isoformat(timespec="seconds"),
      "modelli":summaries,
      "nota":"Audit descrittivo delle 45 coppie interne ai 10 casi Napoli. Le coppie condividono le stesse terne e non sono indipendenti. Nessun riaddestramento o tuning.",
      "file":["R413_COPPIE_R410.csv","R413_TERNE_R410.csv","R413_RAPPORTO.json"]}
    (folder/"R413_RAPPORTO.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=="__main__":
    try: main()
    except Exception as e: print("ERRORE R413:",e);sys.exit(1)

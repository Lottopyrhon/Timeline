"""E.Q DIM R3.8 — motore strutturale indipendente, Python 3.10+."""
import csv, json, math, statistics as st, itertools, argparse
from pathlib import Path
from collections import Counter

LEVELS=(3,5,10,20,30,50,100,200,430)

def terna(s):
    if isinstance(s,str):
        import re
        s=re.findall(r'\d+',s)
    t=tuple(sorted(map(int,s)))
    if len(t)!=3 or len(set(t))!=3 or not all(1<=n<=90 for n in t): raise ValueError(f'Terna non valida: {s}')
    return t

def load(path):
    out={}
    with open(path,encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f,delimiter=';')
        for row in reader:
            r={str(k).strip().upper():str(v).strip() for k,v in row.items() if k}
            t=terna(r.get('TERNA') or [r.get('N1') or r.get('N1_TERNA'),r.get('N2') or r.get('N2_TERNA'),r.get('N3') or r.get('N3_TERNA')])
            v=next((r[k] for k in ('VS','VS_EMULATO','V.S.','V_S') if r.get(k)),None)
            if v is None: raise ValueError('Colonna VS o VS_EMULATO mancante')
            v=float(v.replace(',','.'))
            if not math.isfinite(v): raise ValueError('VS non finito')
            if t in out: raise ValueError(f'Terna duplicata: {t}')
            out[t]=(v,r)
    if not out: raise ValueError('CSV vuoto')
    return out

def ranks(d):
    ordered=sorted(d,key=lambda t:(-d[t][0],t)); n=len(ordered); rank={}; i=0
    while i<n:
        j=i+1
        while j<n and d[ordered[j]][0]==d[ordered[i]][0]: j+=1
        for t in ordered[i:j]: rank[t]=(i+j+1)/2
        i=j
    return ordered,rank

def corr(a,b):
    ma,mb=st.mean(a),st.mean(b); x=[v-ma for v in a]; y=[v-mb for v in b]
    den=math.sqrt(sum(v*v for v in x)*sum(v*v for v in y))
    return sum(i*j for i,j in zip(x,y))/den if den else None

def quant(x,q):
    s=sorted(x); p=(len(s)-1)*q; i=int(p); j=min(i+1,len(s)-1); return s[i]+(s[j]-s[i])*(p-i)

def fmt(t): return '-'.join(f'{n:02d}' for n in t)

def score(c,s,r): return 100*(.40*c+.30*s+.30*r)

def analyze(a,b,expected=860,strict=True):
    if set(a)!=set(b): raise ValueError(f'Universi differenti: solo DIM06={len(set(a)-set(b))}, solo DIM07={len(set(b)-set(a))}')
    if strict and len(a)!=expected: raise ValueError(f'Attese {expected} terne, trovate {len(a)}')
    o6,r6=ranks(a); o7,r7=ranks(b); n=len(a)
    if n<2: raise ValueError('Servono almeno due terne')
    rows=[]
    for t in sorted(a):
        v6,v7=a[t][0],b[t][0]; p6=(n-r6[t])/(n-1); p7=(n-r7[t])/(n-1)
        c=(p6+p7)/2; s=1-abs(p6-p7); r=1-abs(r6[t]-r7[t])/(n-1)
        z=score(c,s,r); scenarios=[score(c,s,r),100*c,100*s,100*r,score(min(p6,p7),s,r)]
        rows.append(dict(TERNA=fmt(t),VS_DIM06=v6,VS_DIM07=v7,RANGO_DIM06=r6[t],RANGO_DIM07=r7[t],PERCENTILE_DIM06=p6,PERCENTILE_DIM07=p7,DELTA_VS=abs(v6-v7),EQ_C=100*c,EQ_S=100*s,EQ_R=100*r,EQ_K=100*(1-s),EQ_SCORE=z,EQ_ROB_MIN=min(scenarios),EQ_ROB_MAX=max(scenarios),EQ_GIUDIZIO='CONVERGENZA FORTE' if z>=80 else 'PARZIALE' if z>=65 else 'DEBOLE',NOTE='Score strutturale, non probabilità; storico non valutato'))
    rows.sort(key=lambda x:(-x['EQ_SCORE'],x['TERNA']))
    pair=[]; single=[]
    for k,target in [(2,pair),(1,single)]:
        for item in itertools.combinations(range(1,91),k):
            x=[t for t in a if set(item).issubset(t)]; m=len(x)
            if not m: continue
            q6=[(n-r6[t])/(n-1) for t in x]; q7=[(n-r7[t])/(n-1) for t in x]
            c=(st.mean(q6)+st.mean(q7))/2; s=1-abs(st.mean(q6)-st.mean(q7)); r=1-st.mean(abs(r6[t]-r7[t])/(n-1) for t in x)
            rec=dict(ELEMENTO=fmt(item),TERNE=m,EQ_C=100*c,EQ_S=100*s,EQ_R=100*r,EQ_SCORE=score(c,s,r))
            for level in LEVELS:
                rec[f'DIM06_TOP{level}']=sum(r6[t]<=level for t in x); rec[f'DIM07_TOP{level}']=sum(r7[t]<=level for t in x)
            target.append(rec)
        target.sort(key=lambda x:(-x['EQ_SCORE'],x['ELEMENTO']))
    globalstats={'n':n,'pearson_vs':corr([a[t][0] for t in sorted(a)],[b[t][0] for t in sorted(a)]),'spearman':corr([r6[t] for t in sorted(a)],[r7[t] for t in sorted(a)])}
    for level in LEVELS:
        x={t for t in a if r6[t]<=level}; y={t for t in b if r7[t]<=level}; union=x|y
        globalstats[f'TOP{level}_intersezione']=len(x&y); globalstats[f'TOP{level}_jaccard']=len(x&y)/len(union) if union else None
    for label,d in [('DIM06',a),('DIM07',b)]:
        vals=[v[0] for v in d.values()]; med=st.median(vals)
        globalstats[label]={'min':min(vals),'max':max(vals),'media':st.mean(vals),'dev_std':st.pstdev(vals),'mediana':med,'MAD':st.median(abs(v-med) for v in vals),'IQR':quant(vals,.75)-quant(vals,.25)}
    return rows,pair,single,globalstats

def save_csv(path,rows):
    if not rows:return
    with open(path,'w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),delimiter=';'); w.writeheader(); w.writerows(rows)

def run(p6,p7,out,expected=860,strict=True):
    out=Path(out); out.mkdir(parents=True,exist_ok=True)
    rows,pairs,singles,stats=analyze(load(p6),load(p7),expected,strict)
    save_csv(out/'EQ_DIM_TERNE.csv',rows); save_csv(out/'EQ_DIM_AMBI.csv',pairs); save_csv(out/'EQ_DIM_ESTRATTI.csv',singles)
    (out/'EQ_DIM_STATISTICHE.json').write_text(json.dumps(stats,indent=2,ensure_ascii=False),encoding='utf-8')
    lines=['E.Q DIM R3.8 — VERDETTO STRUTTURALE','Nessuna probabilità predittiva o validazione storica certificata.',f'Terne: {len(rows)}','V.G. terna: '+rows[0]['TERNA'], 'V.G.A. ambo: '+pairs[0]['ELEMENTO'], 'V.G.E. estratto: '+singles[0]['ELEMENTO'], 'Spearman: '+str(stats['spearman']), 'Storico: NON VALUTATO']
    (out/'EQ_DIM_VERDETTO.txt').write_text('\n'.join(lines),encoding='utf-8')
    return '\n'.join(lines)

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('dim06');p.add_argument('dim07');p.add_argument('--output',default='risultati_EQ_DIM');p.add_argument('--expected',type=int,default=860);p.add_argument('--allow-other-size',action='store_true'); a=p.parse_args();print(run(a.dim06,a.dim07,a.output,a.expected,not a.allow_other_size))

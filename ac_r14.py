"""Port Python del nucleo Lotto Analyzer AC R1.4 (non clone ASU)."""
from collections import defaultdict
from itertools import product
from functools import lru_cache
WHEELS=('BA','CA','FI','GE','MI','NA','PA','RO','TO','VE','NZ')
DEFAULT=dict(back=40,cycle=4,nc=7,shots=4,hold=2,threshold=100,count=6,weight=.5)
def norm(n): return (n-1)%90+1
@lru_cache(maxsize=32)
def formulas(src):
    slots=[(w,p) for w in WHEELS for p in range(5) if w in src]; out=[]; gross=0
    for a in range(len(slots)):
        for k in range(1,91): out.append((a,-1,1,k,'singola',2)); gross+=2
    for a,b in product(range(len(slots)),repeat=2):
        if a==b: continue
        for k in range(1,91):
            for s in (1,-1):
                gross+=1
                if s==1 and b<a: continue
                out.append((a,b,s,k,'somma' if s==1 else 'differenza',2 if s==1 else 1))
    return slots,out,gross
def ranks(v):
    order=sorted(range(len(v)),key=v.__getitem__); out=[0.]*len(v); i=0
    while i<len(v):
        j=i+1
        while j<len(v) and v[order[j]]==v[order[i]]: j+=1
        for k in range(i,j): out[order[k]]=(i+j-1)/2/89*100
        i=j
    return out
def analyze(archive,end,w,src=None,p=None,stop=None,progress=None):
    p={**DEFAULT,**(p or {})}; src=tuple(x for x in WHEELS if x in (src or WHEELS)); slots,lib,gross=formulas(src)
    start=max(0,end-p['back']+1); shots=p['shots']; hold=p['hold']; nc=p['nc']; cycle=p['cycle']
    if not (0<=end<len(archive)) or not archive[end][1].get(w): raise ValueError('Ruota non attiva alla data origine')
    eligible=[i for i in range(start,end-shots+1) if all(archive[j][1].get(w) for j in range(i,i+shots+1))]
    test=eligible[-hold:] if hold else []
    if len(test)!=hold: raise ValueError(f'Casi esclusi insufficienti {len(test)}/{hold}')
    cutoff=test[0] if test else end
    train=[i for i in range(cutoff-shots,start-1,-cycle) if i+shots<cutoff and i in eligible][:nc][::-1]
    if len(train)!=nc: raise ValueError(f'Casi selezione insufficienti {len(train)}/{nc}; aumentare ritroso')
    vals=[tuple(archive[i][1].get(w,())[pos] if len(archive[i][1].get(w,()))>pos else None for w,pos in slots) for i in range(len(archive))]
    masks=[sum(1<<(n-1) for n in (archive[i][1].get(w) or ())) for i in range(len(archive))]
    window=[0]*len(archive)
    for i in set(train+test):
        for j in range(i+1,i+shots+1): window[i]|=masks[j]
    data=[dict(forms=0,gross=0,structures=set(),supports=set(),oh=0,od=0,oc=0,oi=0,example=None) for _ in range(90)]
    indices=train+test+[end]; scanned=0
    for a,b,s,k,f,mult in lib:
        scanned+=1
        if scanned%8192==0:
            if stop and stop.is_set(): raise InterruptedError('Interrotto')
            if progress: progress(scanned,len(lib))
        seq=[]
        for i in indices:
            x=vals[i][a]; y=vals[i][b] if b>=0 else 0
            seq.append(None if x is None or y is None else norm(x+s*y+k))
        tr=seq[:nc]; hits=sum(n is not None and bool(window[i]&(1<<(n-1))) for i,n in zip(train,tr))
        if None in tr or hits/nc*100+1e-9<p['threshold'] or seq[-1] is None: continue
        n=seq[-1]; d=data[n-1]; d['forms']+=1; d['gross']+=mult; d['structures'].add((f,a,b)); d['supports'].add(slots[a][0]);
        if b>=0: d['supports'].add(slots[b][0])
        if d['example'] is None: d['example']=(slots[a],slots[b] if b>=0 else None,s,k)
        oo=[None if n is None else bool(window[i]&(1<<(n-1))) for i,n in zip(test,seq[nc:-1])]
        d['od']+=sum(x is not None for x in oo); d['oh']+=sum(x is True for x in oo); d['oc']+=bool(oo) and all(x is True for x in oo); d['oi']+=any(x is None for x in oo)
    rr=ranks([len(d['structures']) for d in data]); mx=max(d['forms'] for d in data); rows=[]
    for n,d in enumerate(data,1):
        if not d['forms']: continue
        a=100*d['forms']/mx; c=rr[n-1]; rows.append(dict(n=n,a=a,c=c,score=p['weight']*a+(1-p['weight'])*c,forms=d['forms'],gross=d['gross'],structures=len(d['structures']),supports=sorted(d['supports']),oh=d['oh'],od=d['od'],oc=d['oc'],oi=d['oi'],example=d['example']))
    return dict(rows=rows,train=train,test=test,cutoff=cutoff,gross=gross,unique=len(lib),scanned=scanned)
def sorted_rows(r,key='score'):
    return sorted(r['rows'],key=lambda d:(-d[key],-d['c'],d['n']))
def signals(r,count=6):
    return {d['n']:{'ALGORITMICA_R14','CONVERGENZA_R14'} for d in sorted_rows(r)[:count]}

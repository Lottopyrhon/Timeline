"""Timeline R3.4: conteggio eventi indicizzato, equivalente a eventi.py."""
from bisect import bisect_left
from eventi import SOGLIE

def prepara_eventi(rows):
    pos={n:[] for n in range(1,91)}
    for i,(_,nums) in enumerate(reversed(rows)):
        for n in nums: pos[n].append(i)
    return pos

def conta(pos, finestra, soglie=SOGLIE):
    risultati=[0]*len(soglie)
    successi=0
    limite=max(soglie)
    start=1 if pos and pos[0]==0 else 0
    for i in range(start,len(pos)):
        if i>0 and pos[i]-pos[i-1]<=finestra: successi+=1
        k=i-start+1
        for j,s in enumerate(soglie):
            if k<=s: risultati[j]=successi
        if k>=limite: break
    return risultati

def misura_eventi_veloci(indice,terna):
    out={}
    gruppo=sorted(set().union(*(indice[n] for n in terna)))
    for dim,f in ((18,18),(7,7)):
        for idx,n in enumerate(terna,1):
            for j,v in enumerate(conta(indice[n],f),1):
                out[f"E{dim}_N{idx}_{j}"]=v
        aa=conta(gruppo,f)
        same=[]
        for p in gruppo:
            if p==0: continue
            ok=False
            for n in terna:
                pp=indice[n]; i=bisect_left(pp,p)
                if i<len(pp) and pp[i]==p and i>0 and p-pp[i-1]<=f:
                    ok=True; break
            same.append(ok)
            if len(same)>=max(SOGLIE): break
        for j,v in enumerate(aa,1): out[f"E{dim}_ANY_{j}"]=v
        for j,k in enumerate(SOGLIE,1): out[f"E{dim}_SELF_{j}"]=sum(same[:k])
    return out

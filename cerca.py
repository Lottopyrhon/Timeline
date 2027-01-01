from timeline_r import carica,data_iso
from itertools import product
D,_=carica('Estrazionales lotto.txt')
for w,d,ns,targets in [('NA','19/12/2026',(21,34,41),[(3,5,48),(2,7,40),(2,7,45)]),('RO','18/06/2026',(11,63,64),[(4,12,60),(4,9,49),(7,12,50)])]:
 rows=list(reversed([r for r in D[w] if r[0]<=data_iso(d)]))
 print(w)
 for n,t in zip(ns,targets):
  pos=[i for i,(_,a) in enumerate(rows) if n in a]
  best=[]
  for skip in range(3):
   for h in range(1,41):
    vals=tuple(sum(any(q<p and p-q<=h for q in pos) for p in pos[skip:skip+k]) for k in (6,13,73))
    err=sum(abs(a-b) for a,b in zip(vals,t))
    best.append((err,skip,h,vals))
  print(n,sorted(best)[:5])

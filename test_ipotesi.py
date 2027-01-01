import sys,csv
from datetime import timedelta
from timeline_r import carica,data_iso

data,sha=carica('Estrazionales lotto.txt')
for w,d,ns,target in [('NA','19/12/2026',(21,34,41),[(3,5,48),(2,7,40),(2,7,45)]),('RO','18/06/2026',(11,63,64),[(4,12,60),(4,9,49),(7,12,50)])]:
 rows=list(reversed([r for r in data[w] if r[0]<=data_iso(d)]))
 print(w)
 for n,t in zip(ns,target):
  pos=[i for i,(_,a) in enumerate(rows) if n in a and i>0]
  print(n,t)
  for mode in ('calendar','draws'):
   for hs in ((18,6,18),(18,18,18),(7,7,7),(6,13,73)):
    vals=[]
    for k,h in zip((6,13,73),hs):
     hits=0
     for p in pos[:k]:
      for q in range(max(0,p-h if mode=='draws' else 0),p):
       if mode=='calendar' and (rows[p][0]-rows[q][0]).days>7*h: continue
       if n in rows[q][1]: hits+=1;break
     vals.append(hits)
    print(mode,hs,vals)

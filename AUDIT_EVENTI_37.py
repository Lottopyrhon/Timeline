"""AUDIT 37: ricerca discreta esplorativa su ranghi documentati.
Python 3.10+, sola libreria standard. Non modifica Timeline-R.
Input CSV separato da ; : caso;ruota;data;dim;terna;VS_AUTORE;R01...R28
Colonne R facoltative: solo ranghi definiti e disponibili. Gruppo caso indivisibile.
"""
import argparse,csv,json,itertools,statistics,hashlib
from pathlib import Path

def read(p):
 raw=Path(p).read_bytes(); text=raw.decode('utf-8-sig').splitlines()
 rows=list(csv.DictReader(text,delimiter=';')); cols=[f'R{i:02}' for i in range(1,29)]
 required={'caso','ruota','data','dim','terna','VS_AUTORE'}
 if not rows or not required<=set(rows[0]): raise ValueError('Intestazione o righe mancanti')
 seen=set()
 for r in rows:
  key=(r['caso'],r['ruota'],r['data'],r['dim'],r['terna'])
  if key in seen: raise ValueError(f'Duplicato: {key}')
  seen.add(key)
  r['_y']=int(r['VS_AUTORE'])
  r['_x']={c:int(r[c]) for c in cols if r.get(c,'').strip()}
  if any(v<1 for v in r['_x'].values()): raise ValueError('I ranghi devono essere positivi')
 return rows,cols,hashlib.sha256(raw).hexdigest()

def mae(a): return sum(abs(x) for x in a)/len(a) if a else None

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('matrice');p.add_argument('output',nargs='?',default='risultati37');p.add_argument('--coeff',type=int,default=3);p.add_argument('--holdout',default='',help='ID caso riservato, ripetibile separato da virgole');a=p.parse_args()
 if not 1<=a.coeff<=10: p.error('coeff deve essere fra 1 e 10')
 rows,cols,sha=read(a.matrice); hold=set(filter(None,a.holdout.split(','))); known={r['caso'] for r in rows}
 if hold-known: p.error('Casi holdout non presenti')
 train=[r for r in rows if r['caso'] not in hold]; test=[r for r in rows if r['caso'] in hold]
 available=[c for c in cols if all(c in r['_x'] for r in rows)]
 out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
 with (out/'copertura.csv').open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f,delimiter=';');w.writerow(['rango','presenti','totale','usabile','motivo']);w.writerows((c,sum(c in r['_x'] for r in rows),len(rows),int(c in available),'documentare definizione e verso' if c in available else 'dati incompleti') for c in cols)
 if not train: raise ValueError('Nessuna riga di ricerca')
 if len(available)<1: raise ValueError('Nessun rango completo: vedere copertura.csv')
 # Una o due componenti; intercetta mediana degli scarti di training.
 results=[]
 for k in (1,2):
  for names in itertools.combinations(available,k):
   for weights in itertools.product(range(-a.coeff,a.coeff+1),repeat=k):
    if 0 in weights: continue
    def base(r):return sum(r['_x'][c]*v for c,v in zip(names,weights))
    b=statistics.median_low([r['_y']-base(r) for r in train])
    def errors(rs):return [base(r)+b-r['_y'] for r in rs]
    e=errors(train); t=errors(test)
    results.append((mae(e),-sum(x==0 for x in e),max(map(abs,e)),names,weights,b,mae(t),sum(x==0 for x in t),len(t)))
 results.sort(key=lambda r:r[:6]);
 with (out/'formule.csv').open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f,delimiter=';');w.writerow(['mae_training','esatti_negativi','errore_max_training','ranghi','coefficienti','intercetta','mae_holdout','esatti_holdout','n_holdout']);w.writerows(results)
 best=results[0]; meta={'sha256_matrice':sha,'righe':len(rows),'casi':sorted(known),'holdout':sorted(hold),'ranghi_completi':available,'formule_testate':len(results),'perimetro':f'1-2 ranghi, coefficienti interi non nulli in [-{a.coeff},{a.coeff}], intercetta mediana training','migliore_training':best,'avvertenza':'Ricerca esplorativa; non certifica V.S. autore, né definizioni dei ranghi. Holdout necessario; controllare provenienza e verso.'}
 (out/'report37.json').write_text(json.dumps(meta,indent=2,ensure_ascii=False),encoding='utf-8');print(json.dumps(meta,indent=2,ensure_ascii=False))
if __name__=='__main__':main()

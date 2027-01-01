"""LAB R3 RIDOTTO 1.0 - Python 3.10+, standard library.
Legge il log del LAB multiruota, non modifica motori. V.S. emulato.
"""
import argparse, csv, re, itertools
from collections import Counter, defaultdict
from pathlib import Path
RUOTE='BA CA FI GE MI NA PA RO TO VE NZ'.split()
HEADER=re.compile(r'(\d{4}-\d{2}-\d{2})\s+([A-Z]{2}):\s*calcolo\s+6\s+profili',re.I)
ROW=re.compile(r'^\s*\d+\s+(\d{1,2})-(\d{1,2})-(\d{1,2})\s+(\d+)\b')
def leggi(path):
    g=defaultdict(list); key=None; block=None
    for line in Path(path).read_text(encoding='utf-8-sig',errors='replace').splitlines():
        h=HEADER.search(line)
        if h: key=(h[1],h[2].upper()); continue
        if 'TIMELINE R - V.S. EMULATO' in line:
            if key is None or block is not None: raise ValueError('Intestazione o blocco non valido')
            block=[]; continue
        if block is not None:
            m=ROW.match(line)
            if m:
                t=tuple(sorted(map(int,m.group(1,2,3))))
                if len(set(t))!=3 or not all(1<=n<=90 for n in t) or t in block: raise ValueError('Terna duplicata o non valida')
                block.append(t)
            elif 'MINIMO:' in line:
                if len(block)<10: raise ValueError(f'{key}: meno di 10 terne')
                g[key].append(block[:10]); block=None
    if block is not None: raise ValueError('Blocco finale incompleto')
    for k,v in g.items():
        if len(v)!=6: raise ValueError(f'{k}: trovati {len(v)} profili, attesi 6')
    return g

def prepara(prof):
    tc=Counter(t for top in prof for t in top)
    ac=Counter(a for top in prof for t in top for a in itertools.combinations(t,2))
    nc=Counter(n for top in prof for t in top for n in t)
    cons=sorted(tc,key=lambda t:(-(6*tc[t]+2*sum(ac[a] for a in itertools.combinations(t,2))+sum(nc[n] for n in t)),t))[:10]
    cand=defaultdict(lambda:{'r':0,'p':0,'d':set(),'c':set()})
    for i,top in enumerate(prof):
        for t in top:
            for a in itertools.combinations(t,2): cand[a]['d'].add(i)
    for nome,top in zip(('P','C'),(prof[1],cons)):
        for pos,t in enumerate(top,1):
            for a in itertools.combinations(t,2):
                x=cand[a]; x['r']+=1; x['p']+=11-pos; x['c'].add(nome)
    return cand

def calcola(g,data):
    if any((data,r) not in g for r in RUOTE): raise ValueError('Indagine incompleta: servono tutte le 11 ruote')
    dati={r:prepara(g[data,r]) for r in RUOTE}; out=[]
    for r,c in dati.items():
        mr=max(x['r'] for x in c.values()); mp=max(x['p'] for x in c.values()); rows=[]
        for a,x in c.items():
            altre=sum(a in v for rr,v in dati.items() if rr!=r)
            s=25*x['r']/mr+20*len(x['d'])/6+15*len(x['c'])/2+20*altre/10+10*x['p']/mp
            rows.append(dict(ruota=r,ambo='-'.join(f'{n:02}' for n in a),indice=round(s,2),ricorrenze=x['r'],profili=len(x['d']),classifiche=len(x['c']),altre_ruote=altre,persistenza='ND'))
        rows.sort(key=lambda x:(-x['indice'],-x['profili'],-x['ricorrenze'],x['ambo'])); out.append(rows[0])
    return sorted(out,key=lambda x:(-x['indice'],-x['profili'],-x['ricorrenze'],x['ruota']))

def formatta(data,rows):
    lines=['='*58,'TIMELINE LAB R3 RIDOTTO - MULTIRUOTA','='*58,f'DATA: {data} | RUOTE: 11/11 | PROFILI: 66/66','TOP10 per profilo | V.S. EMULATO | indice su 90','Persistenza: ND (non misurata)','','POS RUOTA AMBO   INDICE   DIM   CLASS  ALTRE']
    for i,x in enumerate(rows,1): lines.append(f'{i:2}  {x["ruota"]:<4} {x["ambo"]}  {x["indice"]:5.2f}/90  {x["profili"]}/6   {x["classifiche"]}/2    {x["altre_ruote"]}/10')
    lines+=['','='*58,'QUADRO RIDOTTO - SELEZIONE AUTOMATICA']
    for x in rows[:2]: lines.append(f'  {x["ruota"]:<4}   {x["ambo"]}   INDICE {x["indice"]:.2f}/90')
    lines+=['2 RUOTE / 2 AMBI / 4 NUMERI','VERIFICA 1-2-3 COLPI: NON ESEGUITA','='*58]
    return '\n'.join(lines)+'\n'

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('log'); ap.add_argument('--data'); ap.add_argument('--output',default='RISULTATI_R3_RIDOTTO'); a=ap.parse_args()
    g=leggi(a.log); dates=sorted(d for d,r in g if all((d,x) in g for x in RUOTE))
    if not dates: raise ValueError('Nessuna data completa nel log')
    d=a.data or dates[-1]
    if re.fullmatch(r'\d{2}/\d{2}/\d{4}',d): d='-'.join(reversed(d.split('/')))
    rows=calcola(g,d); out=Path(a.output); out.mkdir(parents=True,exist_ok=True)
    report=formatta(d,rows); print(report); (out/'QUADRO_RIDOTTO.txt').write_text(report,encoding='utf-8')
    for name,rs in [('CLASSIFICA_11_RUOTE.csv',rows),('SELEZIONE_2_RUOTE.csv',rows[:2])]:
        with (out/name).open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]),delimiter=';'); w.writeheader(); w.writerows(rs)
if __name__=='__main__': main()

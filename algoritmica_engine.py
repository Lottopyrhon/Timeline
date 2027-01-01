"""Prototipo AC separato dal motore ASU: regole fisse, non apprendimento."""
from convergenza_engine import mod90

def famiglie():
    # Una sola data sorgente, ultima estrazione disponibile alla data origine.
    return {
      'TRASLAZIONE':lambda h,o:{mod90(a+k) for a in h[o][1] for k in (-9,-1,1,9)},
      'COPPIE':lambda h,o:{mod90(a+b) for a in h[o][1] for b in h[o][1] if a<b},
      'DIFFERENZE':lambda h,o:{mod90(abs(a-b)) for a in h[o][1] for b in h[o][1] if a<b},
    }

def simmetrici(h,o):
    # Dicembre dell'anno corrente, stessa ruota, somma 90; non retroattivo.
    return {n for i in range(o+1) if h[i][0].year==h[o][0].year and h[i][0].month==12 for a in h[i][1] for n in (a,90-a) if 1<=n<=89 and 90-a in h[i][1]}

def audit_simmetrici(h,start,end):
    from itertools import combinations
    for i,(d,nums) in enumerate(h):
        if not start<=d<=end or d.month!=12: continue
        for a,b in combinations(nums,2):
            if a+b!=90: continue
            future=h[i+1:i+7]; six=future[5] if len(future)==6 else None
            matches=sum(n in six[1] for n in (a,b)) if six else None
            yield dict(DATA=str(d),AMBO=f'{a:02d}-{b:02d}',DISPONIBILI=len(future),DATA_SESTO=str(six[0]) if six else '',COMPONENTI=matches if six else '',ESITO=('AMBO' if matches==2 else 'UN_COMPONENTE' if matches==1 else 'NESSUNO') if six else 'N/D',DETTAGLIO='|'.join(f'{x}:{"-".join(map(str,y))}' for x,y in future))

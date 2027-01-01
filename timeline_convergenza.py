"""Classificazione disgiunta e confronto prospettico; nessun ordinamento usa l'esito."""
import eq_dim
from convergenza_engine import classifica

def gruppi(a,b,signals,k):
    rows,*_=eq_dim.analyze(a,b,expected=len(a))
    eqorder=[eq_dim.terna(r['TERNA']) for r in rows]
    ts=set(eqorder[:k]); algorder=classifica(signals); alg=set(algorder[:k])
    eqrank={t:i for i,t in enumerate(eqorder)}; arank={n:i for i,n in enumerate(algorder)}
    result={'A':[],'B':[],'C':[],'D':[]}
    for t in a:
        t1=bool(set(t)&alg); t2=t in ts
        g='A' if t1 and t2 else 'B' if t2 else 'C' if t1 else 'D'
        result[g].append(t)
    def key(t):
        best=min((arank.get(n,999) for n in t),default=999)
        support=sum(len(signals.get(n,())) for n in t)
        return (-support,best,eqrank.get(t,10**9),t)
    for g in result: result[g].sort(key=key)
    return result

def scegli(groups,k):
    return {g:ts[:k] for g,ts in groups.items()}

def budget_comune(groups,k):
    return min([k]+[len(groups[g]) for g in 'ABCD'])

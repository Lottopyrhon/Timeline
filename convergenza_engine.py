"""Convergenza per famiglie, mai per conteggio formule duplicate."""
from collections import defaultdict

def mod90(n): return (n-1)%90+1

def segnali(history, origin, families):
    out=defaultdict(set)
    for fam, fn in families.items():
        for n in fn(history,origin):
            if not 1<=n<=90: raise ValueError('Numero fuori intervallo')
            out[n].add(fam)
    return out

def classifica(signals):
    return sorted(signals,key=lambda n:(-len(signals[n]),n))

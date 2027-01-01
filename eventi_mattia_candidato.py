"""Ipotesi sperimentale, NON formula ASU certificata.
Finestre configurabili sulle ultime uscite; default 6,13,73.
"""
USCITE=(6,13,73)

def eventi_individuali_mattia(rows, numero, orizzonte=18, include_riferimento=False, finestre=USCITE):
    finestre=tuple(int(x) for x in finestre)
    if not finestre or any(x<1 for x in finestre) or tuple(sorted(set(finestre))) != finestre:
        raise ValueError('Finestre: indicare interi positivi, distinti e in ordine crescente')
    if orizzonte<1: raise ValueError('Orizzonte positivo richiesto')
    rev=[set(nums) for _,nums in reversed(rows)]
    pos=[i for i,nums in enumerate(rev) if numero in nums]
    if not include_riferimento:
        pos=[i for i in pos if i>0]
    if len(pos)<max(finestre):
        raise ValueError(f'Storico insufficiente per la finestra {max(finestre)}')
    return [sum(any(0<p-q<=orizzonte for q in pos) for p in pos[:k]) for k in finestre]

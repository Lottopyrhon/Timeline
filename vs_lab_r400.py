"""Laboratorio V.S. R400. Non certifica la formula originale."""
from dataclasses import dataclass
from typing import Optional

WINDOWS={6:(5,12,24,36,48,72),7:(12,24,36,48,60,232)}
# Riferimenti trascritti dalla discussione precedente; non scaricati in questa versione.
ROMA=dict(dim=7, spatial=(4,11,18,26,33,141),
          temporal=(8,19,29,40,50,235),
          events=(76,62,69), wheel_weight=720, all_weight=82)

@dataclass(frozen=True)
class Components:
    dim:int
    spatial:tuple
    temporal:tuple
    events:tuple
    wheel_weight:Optional[int]
    all_weight:Optional[int]

def _ints(seq, n, name):
    if len(seq)!=n or any(type(x) is not int or x<0 for x in seq):
        raise ValueError(f"{name}: servono {n} interi non negativi")
    return tuple(seq)

def calculate(c):
    if c.dim not in WINDOWS: raise ValueError("Solo DIM 6 e 7")
    f=WINDOWS[c.dim]
    s=_ints(c.spatial,6,"Spaziali")
    t=_ints(c.temporal,6,"Temporali")
    e=_ints(c.events,3,"Eventi")
    for x in (c.wheel_weight,c.all_weight):
        if x is not None and (type(x) is not int or x<0): raise ValueError("Pesi non validi")
    # Scarti pubblicati per DIM07; DIM06 è una estensione sperimentale.
    spatial=sum(f)-sum(s)
    mass=c.dim*spatial
    theoretical_t=c.dim*sum(f)
    observed_t=sum(t[:5])+c.dim*t[5]
    temporal=theoretical_t-observed_t
    k=c.dim*f[-1]
    events=sum(e)
    d=spatial+temporal+events
    dm=mass+temporal+events
    p=None if c.wheel_weight is None or c.all_weight is None else c.wheel_weight+c.all_weight
    out=dict(dim=c.dim,spatial=spatial,mass=mass,temporal=temporal,events=events,
             D=d,D_mass=dm,P=p,K=k,
             C=k-d,
             C_mass=k-dm,
             F03=None if p is None else 2*d+p-k,
             F04=None if p is None else 2*dm+p-k,
             status="IPOTESI - NON V.S. ORIGINALE")
    return out

def roma_fixture():
    return calculate(Components(**ROMA))

def spatial_from_archive(rows,dim,terna):
    import timeline_r
    rev,prof=timeline_r.profili(rows,dim)
    if dim==6:
        from dim06_verificata import prepara
        prof=prepara(prof)
    return timeline_r.misura(terna,rev,prof,timeline_r.FINESTRE[dim],dim)

def report(c, targets=()):
    r=calculate(c)
    lines=[f"LABORATORIO V.S. R400 | DIM {c.dim:02d}",
           "F03 = 2D+P-K; F04 = 2D_massa+P-K",
           "IPOTESI: non usare come V.S. originale.",
           "DIM06: estensione da verificare." if c.dim==6 else "DIM07: modello ricostruito, validazione multi-caso mancante.",
           ""]
    for k in ("spatial","mass","temporal","events","D","D_mass","P","K","C","C_mass","F03","F04"):
        lines.append(f"{k:14s}: {r[k] if r[k] is not None else 'NON DISPONIBILE'}")
    for label,v in targets:
        lines.append(f"Riferimento {label}: {v}; errore F03: {r['F03']-v if r['F03'] is not None else 'n.d.'}; errore F04: {r['F04']-v if r['F04'] is not None else 'n.d.'}")
    return "\n".join(lines)

def benchmark_archive(path):
    """Verifica il motore spaziale su tre casi DIM06 trascritti nel progetto."""
    import timeline_r
    data,sha=timeline_r.carica(path)
    cases=[
        ("BA","22/12/2026",(21,44,61),(2,7,13,21,27,42)),
        ("FI","05/09/2026",(9,78,89),(4,7,11,18,27,43)),
        ("NA","19/12/2026",(21,34,41),(2,5,12,19,26,40)),
        ("RO","18/06/2026",(11,63,64),(4,11,18,26,33,141)),
    ]
    lines=[f"SHA256 {sha}"]
    for w,day,ter,expected in cases:
        dim=7 if w=="RO" else 6
        date=timeline_r.data_iso(day)
        for inc in (True,False):
            rows=[r for r in data[w] if r[0]<date or (inc and r[0]==date)]
            try:
                s,t,p=spatial_from_archive(rows,dim,ter)
                ok=tuple(s)==expected
                lines.append(f"{w} {day} DIM{dim} {'INCLUSA' if inc else 'ESCLUSA'}: S={s} {'OK' if ok else 'NON COINCIDE'} T={t} P_ruota={sum(p) if all(x is not None for x in p) else 'n.d.'}")
            except Exception as exc:
                lines.append(f"{w} {day}: {exc}")
    lines.append("Peso tutte, eventi di riferimento e V.S. non certificati da questo benchmark.")
    return "\n".join(lines)

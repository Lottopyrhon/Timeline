"""Configurazione condivisa R406; finestre derivate dal motore congelato."""
from dataclasses import dataclass
import timeline_r
@dataclass(frozen=True)
class Config:
    dimensione:int
    finestre:tuple
    inclusa:bool

def dimensioni(value):
    if str(value).lower() in ('entrambe','both'): return (6,7)
    d=int(value)
    if d not in (6,7): raise ValueError('Dimensione ammessa: 6, 7 o entrambe')
    return (d,)

def config(d,escludi=False):
    return Config(d,tuple(timeline_r.FINESTRE[d]),not escludi)

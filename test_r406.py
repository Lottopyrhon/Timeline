from datetime import date
import threading
import esito_finale as e
from r406_config import config,dimensioni
from r406_export import esporta

def test_config():
 assert dimensioni('entrambe')==(6,7)
 assert config(7).finestre==(12,24,36,48,60,232)
 assert not config(6,True).inclusa

def test_finale_single(monkeypatch,tmp_path):
 calls=[]
 monkeypatch.setattr(e,'calcola_tutte',lambda jobs,stop,progress:(calls.extend(jobs) or {('RO',7):{'01-02-03':10,'04-05-06':2}}))
 data={'RO':[(date(2026,1,1),(1,2,3,4,5))]}
 r=e.finale(data,['RO'],date(2026,1,1),False,'DIM07',threading.Event(),lambda *x:None,'7')
 assert [j[2] for j in calls]==[7]
 assert r['RO']['dimensioni']==(7,)
 assert r['RO']['terna']=='01-02-03'
 esporta(tmp_path,date(2026,1,1),r,'DIM07',False)
 assert (tmp_path/'R406_ESITO.csv').exists()

def test_reject_structural_single():
 import pytest
 with pytest.raises(ValueError):
  e.finale({'RO':[(date(2026,1,1),(1,2,3,4,5))]},['RO'],date(2026,1,1),False,'STRUTTURALE',threading.Event(),lambda *x:None,'6')

import csv, threading
from pathlib import Path
import r407_engine as E
import r408_validation as V

def base():
    return {'classifica':[(.90,.8,.7,.9,'01-02-03',.7,.8),(.85,.7,.6,.8,'04-05-06',.6,.7)],'ac_righe':[],'comuni':0}
def test_numeric_columns(tmp_path):
    s=E._dettaglio(base(),{'01-02-03':4000,'04-05-06':1000},{'01-02-03':3900,'04-05-06':1100})
    assert s['classifica_r407'][0][3:5]==(4000,3900)
    E.esporta(tmp_path,'date',{'RO':s},'R408',False)
    with (tmp_path/'R408_CLASSIFICA_RO.csv').open(encoding='utf-8-sig') as f: rows=list(csv.DictReader(f,delimiter=';'))
    assert len(rows)==2 and rows[0]['VS_EMULATO_DIM07']=='3900' and rows[0]['SCORE_R406']=='0.9'
def test_metrics():
    rows=[['','','','',100,105,5,5,'','','OK',''],['','','','',200,180,20,10,'','','OK','']]
    m=V.metrics(rows)
    assert m[0]==2 and m[1]==12.5 and m[2]==7.5 and m[6:]==[50,100]
def test_conflicts_and_modes():
    refs=[dict(DATA='18/06/2026',RUOTA='RO',DIM='7',TERNA='11-63-64',VS_ORIGINALE=x,STATO='CONFERMATO',ESTRAZIONE='INCLUSA') for x in ('2136','199')]
    rows=V.valida({},refs)
    assert all(r[10]=='NON_CONFRONTABILE' and 'contraddittori' in r[11] for r in rows)
    assert V.metrics(rows)[0]==0

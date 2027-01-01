"""Certificazione cache audit: identità archivio, motore, parametri e CSV."""
import csv, hashlib, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
BASE=Path(__file__).resolve().parent
MOTORI=('timeline_r.py','emulatore_timeline.py','vs_emulatore_v12.py','integrazione.py','eventi.py','eventi_fast_r34.py')
def sha(path):
 h=hashlib.sha256()
 with Path(path).open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
 return h.hexdigest()
def firma(archivio,data,ruota,dim,escludi,archive_sha=None):
 return dict(schema=1,sha256_archivio=archive_sha or sha(archivio),data=data,ruota=ruota,dim=dim,include_data=not escludi,popolazione='860',motori={n:sha(BASE/n) for n in MOTORI if (BASE/n).is_file()})
def meta(path): return Path(str(path)+'.audit.json')
def certificato(path,expected):
 try:
  m=json.loads(meta(path).read_text(encoding='utf-8')); return all(m.get(k)==v for k,v in expected.items()) and m['sha256_csv']==sha(path)
 except (OSError,ValueError,KeyError): return False
def valida(path):
 with Path(path).open(encoding='utf-8-sig',newline='') as f:
  rows=list(csv.DictReader(f,delimiter=';'))
 from audit_mattia_acquafresca import terna,column,value,pick
 if len(rows)!=860 or not column(rows[0],'TERNA') or not column(rows[0],'VS'): raise ValueError('Attese 860 terne con V.S.')
 ts=[terna(pick(r,'TERNA')) for r in rows]
 if None in ts or len(set(ts))!=860 or any(value(r,'VS') is None for r in rows): raise ValueError('Terne duplicate/non valide o V.S. mancanti')
def ensure(folder,archivio,data,ruota,dim,escludi=False,force=False,archive_sha=None):
 folder=Path(folder); folder.mkdir(parents=True,exist_ok=True)
 from datetime import datetime
 key=datetime.strptime(data,'%d/%m/%Y').strftime('%Y%m%d'); target=folder/f'{ruota}_{key}_DIM{dim:02d}_classifica.csv'
 expected=firma(archivio,data,ruota,dim,escludi,archive_sha)
 if not force and certificato(target,expected):
  try: valida(target); return target,'RIUTILIZZATO_CERTIFICATO'
  except (OSError,ValueError): pass
 with tempfile.TemporaryDirectory(prefix='.audit_',dir=folder) as td:
  cmd=[sys.executable,str(BASE/'emulatore_timeline.py'),'--archivio',str(Path(archivio).resolve()),'--data',data,'--ruote',ruota,'--dim',str(dim),'--popolazione','860','--output',td]
  if escludi: cmd.append('--escludi-data')
  subprocess.run(cmd,cwd=BASE,check=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
  generated=Path(td)/target.name
  valida(generated)
  m=dict(expected,sha256_csv=sha(generated))
  # Il metadato viene pubblicato dopo il CSV: una interruzione invalida la cache.
  os.replace(generated,target)
  tmp=Path(td)/'meta.json'; tmp.write_text(json.dumps(m,indent=2,ensure_ascii=False),encoding='utf-8'); os.replace(tmp,meta(target))
 return target,'RIGENERATO_CERTIFICATO'

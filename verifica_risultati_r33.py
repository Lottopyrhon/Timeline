from pathlib import Path
import csv
def main():
 root=Path(__file__).resolve().parent
 files=sorted((root/'risultati_10_ruote').glob('*_classifica.csv'))
 if not files: print('Nessuna classifica nel percorso risultati_10_ruote');return
 for p in files:
  with p.open(encoding='utf-8-sig',newline='') as f:
   rd=csv.DictReader(f,delimiter=';'); rows=list(rd)
  events=[k for k in (rd.fieldnames or []) if k.startswith(('E18_','E7_'))]
  assert len(rows)==860 and len(events)==30 and all(r[k].strip() for r in rows for k in events),p
 print('Classifiche verificate:',len(files))
if __name__=='__main__':main()

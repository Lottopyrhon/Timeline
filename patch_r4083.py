import sys, ast, shutil, os
from pathlib import Path
MARK='# PATCH R408.3 CSV'
def apply(p):
 s=p.read_text(encoding='utf-8-sig'); ast.parse(s)
 if MARK in s: return 'Gia applicata'
 old='''        for c in columns:
            tree.heading(c, text=c)
            tree.column(c, width=105, minwidth=75, stretch=False)'''
 new='''        # PATCH R408.3 CSV
        def norm(c):
            return ''.join(ch for ch in c.upper() if ch.isalnum())
        vs = next((c for c in columns if norm(c) in
                   ('VSEMULATO', 'VSSTIMATO', 'VSAUTORE', 'VS')), None)
        ordered = ([vs] if vs else []) + [c for c in columns if c != vs]
        tree.configure(displaycolumns=ordered)
        for c in ordered:
            label = 'V.S. EMULATO' if c == vs else c
            width = max(90, min(210, len(label) * 9 + 24))
            tree.heading(c, text=label)
            tree.column(c, width=width, minwidth=85, stretch=False,
                        anchor='e' if c == vs else 'center')
        tree.tag_configure('pari', background='#eeeeee')'''
 if s.count(old)!=1: raise ValueError('Blocco tabella non riconosciuto: nessuna modifica')
 out=s.replace(old,new); ast.parse(out)
 backup=p.with_name(p.name+'.bak_r4083')
 if backup.exists(): raise FileExistsError('Backup gia presente: '+str(backup))
 shutil.copy2(p,backup)
 tmp=p.with_suffix('.r4083.tmp')
 try:
  tmp.write_text(out,encoding='utf-8'); os.replace(tmp,p)
 finally:
  tmp.unlink(missing_ok=True)
 return 'Patch applicata. Backup: '+str(backup)
if __name__=='__main__':
 try:
  paths=[Path(sys.argv[1])] if len(sys.argv)>1 else list(Path(__file__).resolve().parent.rglob('Timeline_R35.py'))
  if len(paths)!=1: raise ValueError('Trovati '+str(len(paths))+' file Timeline_R35.py; indicare il percorso esatto.')
  print(apply(paths[0]))
 except Exception as e:
  print('ERRORE:',e); sys.exit(1)

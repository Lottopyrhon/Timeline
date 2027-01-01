import ast, re, shutil, sys
from pathlib import Path

p=Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parent/'Timeline_R35.py'
# BAT passes the project path explicitly.
if not p.is_file(): sys.exit(f'ERRORE: file non trovato: {p}')
raw=p.read_bytes()
try: src=raw.decode('utf-8-sig')
except UnicodeDecodeError: sys.exit('ERRORE: file non UTF-8, nessuna modifica.')
bom=raw.startswith(b'\xef\xbb\xbf')
nl='\r\n' if '\r\n' in src else '\n'
try: ast.parse(src)
except SyntaxError as e: sys.exit(f'ERRORE: sorgente non valido: {e}')
lines=src.splitlines(keepends=True)
# Limit edits to the unique final table identified on GitHub.
anchors=[i for i,l in enumerate(lines) if 'TOP 10 TERNE' in l and 'V.S. EMULATO' in l and 'scrivi(' in l]
if len(anchors)!=1: sys.exit('ERRORE: intestazione TOP10 non univoca; nessuna modifica.')
a=anchors[0]
end=next((i for i in range(a+1,len(lines)) if 'Classifica numerica completa' in lines[i]),None)
if end is None or end-a>30: sys.exit('ERRORE: confine tabella non riconosciuto; nessuna modifica.')
block=lines[a:end]
if 'PATCH R408.4' in ''.join(block): sys.exit('Patch gia presente; nessuna modifica.')
checks=[('header',lambda l:l.lstrip().startswith('header =') and 'RANGO V.S.' in l),('separatore',lambda l:'len(header)' in l and 'scrivi(' in l),('righe',lambda l:'scrivi(f' in l and 'row[2]' in l and 'row[5]' in l)]
idx={}
for key,pred in checks:
 hits=[a+j for j,l in enumerate(block) if pred(l)]
 if len(hits)!=1: sys.exit(f'ERRORE: {key} non riconosciuto in modo univoco; nessuna modifica.')
 idx[key]=hits[0]
def replace(i,body):
 indent=lines[i][:len(lines[i])-len(lines[i].lstrip())]
 lines[i]=indent+body+nl
replace(idx['header'], 'header = f"{\'POS\':>4}  {\'TERNA\':<10}  {\'V.S. 06\':>8}  {\'V.S. 07\':>8}  {\'SCORE R406\':>11}  {\'SCORE R408\':>11}  {\'RANGO V.S.\':>10}"  # PATCH R408.4')
replace(idx['separatore'], 'scrivi("─" * len(header), "info")')
replace(idx['righe'], 'scrivi(f"{i:>4}  {str(row[2]):<10}  {str(row[3]):>8}  {str(row[4]):>8}  {row[5]:>11.4f}  {row[0]:>11.4f}  {row[1]:>10.4f}", "info")')
out=''.join(lines)
try: ast.parse(out)
except SyntaxError as e: sys.exit(f'ERRORE: patch non valida: {e}; nessuna modifica.')
backup=p.with_name(p.name+'.bak_R4084')
if backup.exists(): sys.exit(f'ERRORE: backup gia esistente: {backup}; nessuna modifica.')
shutil.copy2(p,backup)
tmp=p.with_name(p.name+'.tmp_R4084')
try:
 tmp.write_bytes((b'\xef\xbb\xbf' if bom else b'')+out.encode('utf-8'))
 tmp.replace(p)
except Exception:
 tmp.unlink(missing_ok=True)
 raise
print('OK: patch R408.4 installata:',p)
print('Backup:',backup)

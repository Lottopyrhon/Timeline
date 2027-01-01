from pathlib import Path
import sys, hashlib, shutil, datetime, py_compile
base=Path(sys.argv[1]).resolve(); candidates=[base,base.parent]+[p for p in base.parent.iterdir() if p.is_dir()]; matches=[p for p in candidates if (p/'Timeline_R35.py').is_file()]; matches=[p for p in matches if p != Path(__file__).resolve().parent]; root=matches[0] if len(matches)==1 else None; source=Path(__file__).with_name('Timeline_R35.py'); target=(root/'Timeline_R35.py') if root else base/'Timeline_R35.py'
if root is None: sys.exit('ERRORE: cartella principale non identificata in modo univoco. Copia PATCH_R408_3 dentro la cartella che contiene Timeline_R35.py e riprova.')
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
if not target.is_file(): sys.exit('ERRORE: Timeline_R35.py non trovato nella cartella principale.')
if sha(target)==sha(source): print('Patch gia installata; nessuna modifica.'); sys.exit(0)
if sha(target) not in {'7790cede0585453cbd18c459600b759bffda29558c6d38fbc1edac4604e51b2e'}: sys.exit('ERRORE: versione diversa dalla R408.2 verificata. Nessuna modifica.')
py_compile.compile(str(source),doraise=True)
b=root/('backup_R4083_'+datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f')); b.mkdir(); shutil.copy2(target,b/target.name)
tmp=target.with_suffix('.r4083.tmp'); shutil.copy2(source,tmp)
if sha(tmp)!=sha(source): tmp.unlink(); sys.exit('ERRORE copia; originale intatto.')
tmp.replace(target); print('R408.3 installata. Backup:',b)

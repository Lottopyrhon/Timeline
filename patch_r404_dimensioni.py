"""Correzione R404 per i due file R403 recuperati. Eseguire nella cartella del progetto."""
from pathlib import Path
import py_compile
base=Path(__file__).resolve().parent
def replace_once(s,old,new):
    if s.count(old)!=1:
        raise RuntimeError(f"Sostituzione non univoca ({s.count(old)}): {old!r}")
    return s.replace(old,new,1)
lp=base/"laboratorio_mattia_r403.py"
vp=base/"vista_vs_lab_r400.py"
l=lp.read_text(encoding="utf-8")
v=vp.read_text(encoding="utf-8")
l=replace_once(l,"def run(path, dest=OUT):","def run(path, dest=OUT, *, dimensione):\n    dimensione=int(dimensione)\n    if dimensione not in (6,7): raise ValueError('Dimensione ammessa: 6 o 7')")
l=replace_once(l,"'Modalità: DIM06, estrazione inclusa (ipotesi da verificare)'","f'Modalità effettiva: DIM{dimensione:02d}, estrazione inclusa (ipotesi da verificare)'")
l=replace_once(l,"rev,prof=motore.profili(rows,6)\n            from dim06_verificata import prepara\n            prof=prepara(prof)\n            s,tt,p=motore.misura(t,rev,prof,motore.FINESTRE[6],6)","rev,prof=motore.profili(rows,dimensione)\n            if dimensione==6:\n                from dim06_verificata import prepara\n                prof=prepara(prof)\n            s,tt,p=motore.misura(t,rev,prof,motore.FINESTRE[dimensione],dimensione)")
l=replace_once(l,"lab.Components(6,","lab.Components(dimensione,")
l=replace_once(l,"for k,v in ev.items(): row[k]=v","row['dimensione']=dimensione\n            row['benchmark_dimensione']='DIM06 ipotizzata'\n            for k,v in ev.items(): row[k]=v")
l=replace_once(l,"    fields=list(dict.fromkeys", "    for row in details: row['dimensione']=dimensione\n    fields=list(dict.fromkeys")
l=replace_once(l,"dest/'confronto_mattia_40.csv'","dest/f'confronto_mattia_40_dim{dimensione:02d}.csv'")
l=replace_once(l,"dest/'diagnostica_r403.txt'","dest/f'diagnostica_r403_dim{dimensione:02d}.txt'")
l=replace_once(l,"'Formule F03/F04 sperimentali, non V.S. originale.'","'Formule F03/F04 sperimentali, non V.S. originale.', ('Benchmark schermate: DIM06 ipotizzata; confronto diretto.' if dimensione==6 else 'Benchmark schermate: DIM06 ipotizzata; DIM07 confronto esplorativo, non riferimento certificato.' )")
l=replace_once(l,"sys.argv[2] if len(sys.argv)>2 else OUT))","sys.argv[2] if len(sys.argv)>2 else OUT, dimensione=int(sys.argv[3])))")
v=replace_once(v,'path=app.archivio.get().strip()\n        for b in buttons:b.configure(state="disabled")\n        show("Confronto Mattia 40 terne in corso…")','path=app.archivio.get().strip()\n        dimensione=int(dim.get())\n        for b in buttons:b.configure(state="disabled")\n        show(f"Confronto Mattia 40 terne — DIM{dimensione:02d} in corso…")')
v=replace_once(v,"try: result=run(path)","try: result=run(path, dimensione=dimensione)")
# Compilation before writing, backups before replacement
compile(l,str(lp),'exec');compile(v,str(vp),'exec')
for f in (lp,vp):
    backup=f.with_suffix(f.suffix+".bak_r403")
    if backup.exists(): raise FileExistsError(f"Backup già presente: {backup}")
for f in (lp,vp): f.with_suffix(f.suffix+".bak_r403").write_bytes(f.read_bytes())
lp.write_text(l,encoding="utf-8");vp.write_text(v,encoding="utf-8")
print("Patch R404 applicata; backup creati. Riavviare e verificare entrambe le dimensioni.")

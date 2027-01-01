from pathlib import Path
import shutil, ast
base=Path(__file__).resolve().parent
ui=base/'vista_vs_lab_r400.py'
lab=base/'laboratorio_mattia_r403.py'
s=ui.read_text(encoding='utf-8')
old='''        path=app.archivio.get().strip()
        for b in buttons:b.configure(state="disabled")
        show("Confronto Mattia 40 terne in corso…")'''
new='''        path=app.archivio.get().strip()
        dimensione=int(dim.get())
        if dimensione not in (6,7):
            raise ValueError("Selezionare DIM06 o DIM07")
        for b in buttons:b.configure(state="disabled")
        show(f"Confronto Mattia 40 terne — DIM{dimensione:02d} in corso…")'''
if s.count(old)!=1 or s.count('result=run(path)')!=1: raise RuntimeError('Interfaccia diversa: modifica automatica annullata')
s=s.replace(old,new).replace('result=run(path)','result=run(path, dimensione=dimensione)')
l=lab.read_text(encoding='utf-8'); ast.parse(s); ast.parse(l)
for p in (ui,lab): shutil.copy2(p,p.with_suffix(p.suffix+'.bak_r403'))
ui.write_text(s,encoding='utf-8')
print('R404: collegamento DIM corretto. Riavviare il programma.')

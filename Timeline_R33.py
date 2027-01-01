"""Timeline R3.4 — GUI locale; motori originali invariati."""
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from pathlib import Path
import subprocess,sys,threading,queue,csv
BASE=Path(__file__).resolve().parent
def avvia():
 r=tk.Tk();r.title("Timeline R3.4 — emulatore sperimentale");r.geometry("1000x720")
 q=queue.Queue(); busy=False; last=None
 vars={k:tk.StringVar(value=v) for k,v in dict(archivio=str(BASE/'Estrazionales lotto.txt'),data='01/12/2026',ruote='BA',dim='entrambe',terna='21-34-41',finestre_audit='6,13,73',output=str(BASE/'risultati_r34')).items()}
 f=ttk.Frame(r,padding=12);f.pack(fill='x')
 for i,(k,label) in enumerate([('archivio','Archivio locale'),('data','Data GG/MM/AAAA'),('ruote','Ruote separate da spazio (TUTTE)'),('dim','Dimensione'),('terna','Terna audit'),('finestre_audit','Finestre uscite audit (es. 6,13,73)'),('output','Cartella output')]):
  ttk.Label(f,text=label).grid(row=i,column=0,sticky='w',pady=4)
  if k=='dim': ttk.Combobox(f,textvariable=vars[k],values=('6','7','entrambe'),state='readonly').grid(row=i,column=1,sticky='ew')
  else: ttk.Entry(f,textvariable=vars[k]).grid(row=i,column=1,sticky='ew')
  if k in ('archivio','output'):
   def browse(key=k):
    p=filedialog.askopenfilename() if key=='archivio' else filedialog.askdirectory()
    if p:vars[key].set(p)
   ttk.Button(f,text='Sfoglia',command=browse).grid(row=i,column=2)
 f.columnconfigure(1,weight=1)
 excl=tk.BooleanVar();ttk.Checkbutton(f,text='Escludi data richiesta',variable=excl).grid(row=6,column=1,sticky='w')
 bar=ttk.Frame(r,padding=8);bar.pack(fill='x')
 log=tk.Text(r,height=14,wrap='word'); log.pack(fill='both',expand=True,padx=10)
 def launch(audit=False):
  nonlocal busy
  if busy:return
  a={k:v.get().strip() for k,v in vars.items()}
  if not Path(a['archivio']).is_file(): messagebox.showerror('Errore','Archivio locale assente');return
  if audit:
   cmd=[sys.executable,'audit_finestre_mattia.py','--archivio',a['archivio'],'--data',a['data'],'--ruota',a['ruote'],'--terna',a['terna'],'--finestre',a['finestre_audit'],'--output',str(Path(a['output'])/'audit_mattia')]
  else:
   cmd=[sys.executable,'emulatore_timeline.py','--archivio',a['archivio'],'--data',a['data'],'--ruote',*a['ruote'].split(),'--dim',a['dim'],'--output',a['output']]
   if excl.get():cmd.append('--escludi-data')
  Path(a['output']).mkdir(parents=True,exist_ok=True)
  busy=True
  def work():
   try:
    p=subprocess.Popen(cmd,cwd=BASE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace')
    lines=[]
    for line in p.stdout:lines.append(line);q.put(('line',line))
    code=p.wait()
    if not audit and not any('ELABORAZIONI FALLITE: 0' in line for line in lines):code=code or 2
    q.put(('done',code))
   except Exception as e:q.put(('line',str(e)));q.put(('done',-1))
  threading.Thread(target=work,daemon=True).start()
 def view():
  p=filedialog.askopenfilename(initialdir=vars['output'].get(),filetypes=[('CSV','*.csv')])
  if not p:return
  win=tk.Toplevel(r);win.title(Path(p).name)
  with open(p,encoding='utf-8-sig',newline='') as h:
   rd=csv.reader(h,delimiter=';');cols=next(rd);tree=ttk.Treeview(win,columns=cols,show='headings')
   sx=ttk.Scrollbar(win,orient='horizontal',command=tree.xview);sy=ttk.Scrollbar(win,command=tree.yview)
   tree.configure(xscrollcommand=sx.set,yscrollcommand=sy.set)
   tree.grid(row=0,column=0,sticky='nsew');sy.grid(row=0,column=1,sticky='ns');sx.grid(row=1,column=0,sticky='ew');win.rowconfigure(0,weight=1);win.columnconfigure(0,weight=1)
   for c in cols:tree.heading(c,text=c);tree.column(c,width=90)
   for row in rd:tree.insert('', 'end',values=row)
   def detail(event):
    item=tree.identify_row(event.y)
    if not item:return
    vals=tree.item(item,'values')
    win2=tk.Toplevel(win);win2.title('Dettaglio riga / terna');win2.geometry('650x650')
    table=ttk.Treeview(win2,columns=('campo','valore'),show='headings')
    table.heading('campo',text='Campo');table.heading('valore',text='Valore')
    table.column('campo',width=260);table.column('valore',width=350)
    scroll=ttk.Scrollbar(win2,command=table.yview);table.configure(yscrollcommand=scroll.set)
    table.pack(side='left',fill='both',expand=True);scroll.pack(side='right',fill='y')
    for col,val in zip(cols,vals):table.insert('','end',values=(col,val))
   tree.bind('<Double-1>',detail)
 ttk.Button(bar,text='Calcola classifica',command=launch).pack(side='left',padx=4)
 ttk.Button(bar,text='Audit eventi',command=lambda:launch(True)).pack(side='left',padx=4)
 ttk.Button(bar,text='Apri CSV / dettaglio',command=view).pack(side='left',padx=4)
 def studio():
  p=Path(vars['output'].get()).resolve()
  if not p.is_dir():messagebox.showerror('Studio','Cartella risultati assente');return
  def work():
   try:
    proc=subprocess.run([sys.executable,str(BASE/'studio_timeline.py'),str(p)],cwd=BASE,capture_output=True,text=True,encoding='utf-8',errors='replace')
    q.put(('line',proc.stdout+proc.stderr));q.put(('studio',proc.returncode))
   except Exception as e:q.put(('line',str(e)))
  threading.Thread(target=work,daemon=True).start()
 ttk.Button(bar,text='Studio DIM06 / DIM07',command=studio).pack(side='left',padx=4)
 def poll():
  nonlocal busy
  try:
   while True:
    kind,v=q.get_nowait()
    if kind=='line':log.insert('end',v+'\n');log.see('end')
    elif kind=='studio':messagebox.showinfo('Studio','Analisi completata.' if v==0 else 'Analisi non completata: vedere il log.')
    else:busy=False;log.insert('end',f'Fine, codice {v}\n')
  except queue.Empty:pass
  r.after(100,poll)
 poll();r.mainloop()
if __name__=='__main__':avvia()

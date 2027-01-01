import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from eq_dim import run
from pathlib import Path
root=tk.Tk(); root.title('TIMELINE R3.8 — E.Q DIM STRAORDINARIA'); root.geometry('820x600')
paths=[tk.StringVar(),tk.StringVar(),tk.StringVar(value=str(Path.cwd()/'risultati_EQ_DIM'))]
for i,label in enumerate(('Classifica DIM06','Classifica DIM07','Cartella risultati')):
    ttk.Label(root,text=label).grid(row=i,column=0,padx=10,pady=8,sticky='w');ttk.Entry(root,textvariable=paths[i],width=65).grid(row=i,column=1)
    def choose(i=i):
        p=filedialog.askdirectory() if i==2 else filedialog.askopenfilename(filetypes=[('CSV','*.csv'),('Tutti','*.*')]);
        if p: paths[i].set(p)
    ttk.Button(root,text='SFOGLIA',command=choose).grid(row=i,column=2,padx=8)
log=tk.Text(root,width=95,height=25);log.grid(row=4,column=0,columnspan=3,padx=10,pady=10)
def execute():
    try:
        log.delete('1.0','end'); log.insert('end',run(*(p.get() for p in paths)))
    except Exception as e: messagebox.showerror('E.Q DIM',str(e))
ttk.Button(root,text='E.Q DIM — VERIFICA COMPLETA',command=execute).grid(row=3,column=0,columnspan=3,pady=12)
root.mainloop()

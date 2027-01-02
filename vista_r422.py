# -*- coding: utf-8 -*-
"""Vista R422 integrata nella finestra principale di Timeline."""
import csv, subprocess, sys, threading
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

BASE = Path(__file__).resolve().parent

class VistaR422(ttk.Frame):
    def __init__(self, master, archivio_var, data_var):
        super().__init__(master)
        self.archivio_var, self.data_var = archivio_var, data_var
        self.ruota = tk.StringVar(value="BA")
        self.dim = tk.StringVar(value="7")
        self.stato = tk.StringVar(value="Pronto")
        self.csv_path = None
        self._build()

    def _build(self):
        top = ttk.Frame(self, padding=10); top.pack(fill="x")
        ttk.Label(top, text="Ruota").pack(side="left")
        ttk.Combobox(top, textvariable=self.ruota, values=["BA","CA","FI","GE","MI","NA","PA","RO","TO","VE","NZ"], state="readonly", width=7).pack(side="left", padx=5)
        ttk.Label(top, text="Dimensione").pack(side="left", padx=(14,4))
        ttk.Radiobutton(top, text="DIM 6", variable=self.dim, value="6").pack(side="left")
        ttk.Radiobutton(top, text="DIM 7", variable=self.dim, value="7").pack(side="left", padx=5)
        ttk.Button(top, text="CALCOLA R422", command=self.run).pack(side="left", padx=14)
        ttk.Button(top, text="APRI CSV", command=self.open_csv).pack(side="left")
        ttk.Label(top, textvariable=self.stato).pack(side="right")
        info = ttk.Label(self, text="Classifica Ensemble sperimentale • posizione 1 = punteggio previsto più basso • non è il V.S. originale", foreground="#245b42")
        info.pack(anchor="w", padx=12, pady=(0,6))
        cols = ("pos","terna","score","m1","m2")
        self.table = ttk.Treeview(self, columns=cols, show="headings", height=22)
        labels = {"pos":"Pos.","terna":"Terna","score":"Punteggio Ensemble","m1":"Modello senza S_base_6","m2":"Modello senza T_blocchi7_2"}
        widths = {"pos":65,"terna":130,"score":170,"m1":190,"m2":200}
        for c in cols:
            self.table.heading(c, text=labels[c]); self.table.column(c, width=widths[c], anchor="center")
        sy=ttk.Scrollbar(self, orient="vertical", command=self.table.yview)
        sx=ttk.Scrollbar(self, orient="horizontal", command=self.table.xview)
        self.table.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
        self.table.pack(side="left", fill="both", expand=True, padx=(10,0), pady=(0,10))
        sy.pack(side="right", fill="y", pady=(0,10), padx=(0,10))
        self.table.bind("<Double-1>", self.copy_terna)

    def run(self):
        arch=Path(self.archivio_var.get().strip())
        script=BASE/"R422_CLASSIFICATORE_ENSEMBLE.py"
        if not arch.is_file():
            messagebox.showerror("R422","Archivio non trovato."); return
        if not script.is_file():
            messagebox.showerror("R422","Manca R422_CLASSIFICATORE_ENSEMBLE.py."); return
        data=self.data_var.get().strip()
        self.csv_path=BASE/f"R422_{self.ruota.get()}_DIM{self.dim.get()}_{data.replace('/','-')}.csv"
        cmd=[sys.executable,str(script),str(arch),"--ruota",self.ruota.get(),"--data",data,"--dim",self.dim.get(),"--output",str(self.csv_path)]
        self.stato.set("Elaborazione in corso…")
        for item in self.table.get_children(): self.table.delete(item)
        threading.Thread(target=self._worker,args=(cmd,),daemon=True).start()

    def _worker(self,cmd):
        try:
            p=subprocess.run(cmd,cwd=BASE,capture_output=True,text=True,encoding="utf-8",errors="replace")
            if p.returncode: raise RuntimeError((p.stderr or p.stdout or "Errore motore R422")[-3000:])
            rows=[]
            with self.csv_path.open(encoding="utf-8-sig",newline="") as f:
                rows=list(csv.DictReader(f,delimiter=";"))
            self.after(0,lambda:self._show(rows))
        except Exception as e:
            self.after(0,lambda:self._error(str(e)))

    def _show(self,rows):
        for r in rows:
            self.table.insert("","end",values=(r.get("ORDINE_ENSEMBLE",""),r.get("terna",""),f'{float(r.get("PRED_ENSEMBLE_50_50",0)):.6f}',f'{float(r.get("PRED_SENZA_S_BASE6",0)):.6f}',f'{float(r.get("PRED_SENZA_T_BLOCCHI7_2",0)):.6f}'))
        self.stato.set(f"Completato • {len(rows)} terne • CSV salvato")

    def _error(self,msg):
        self.stato.set("Errore")
        messagebox.showerror("R422",msg)

    def open_csv(self):
        if self.csv_path and self.csv_path.is_file():
            import os
            if sys.platform=="win32": os.startfile(str(self.csv_path))
            else: messagebox.showinfo("R422",str(self.csv_path))
        else:
            p=filedialog.askopenfilename(filetypes=[("CSV","*.csv")])
            if p:
                self.csv_path=Path(p)
                rows=[]
                with open(p,encoding="utf-8-sig",newline="") as f: rows=list(csv.DictReader(f,delimiter=";"))
                self._show(rows)

    def copy_terna(self,event=None):
        sel=self.table.selection()
        if sel:
            self.clipboard_clear(); self.clipboard_append(str(self.table.item(sel[0],"values")[1]))

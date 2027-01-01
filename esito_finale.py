"""ESITO FINALE: una scelta per ruota, verifica storica contro il caso e registro degli esiti.

Usa lo stesso motore delle classifiche (timeline_r + vs_emulatore_v12).
Per ogni data passata vede solo le estrazioni fino a quella data e controlla la successiva.
"""
import contextlib, csv, hashlib, io, json, math, os, tempfile
from concurrent.futures import ProcessPoolExecutor, as_completed
from itertools import combinations
from pathlib import Path

import timeline_r
from r406_config import dimensioni, config
import ac_r14
import vs_emulatore_v12
from audit_cache_r361 import MOTORI, sha

BASE = Path(__file__).resolve().parent
CACHE = BASE / "cache_esiti"
REGISTRO = BASE / "registro_esiti.csv"
CAMPI = ["DATA", "RUOTA", "REGOLA", "TERNA", "AMBO", "ESTRATTO"]
REGOLE = {"DIM06": "DIM06 — selezione singola", "DIM07": "DIM07 — selezione singola",
          "STRUTTURALE": "R397 — DIM06 + DIM07 + AC + convergenza + ritardi",
          "CONSENSO": "consenso DIM06 + DIM07", "BASSI": "V.S. emulato più basso (media)",
          "R407": "R407 — predominante + V.S. emulato",
          "R408": "R408 — predominante + V.S. emulato + validazione"}

# valori del puro caso per una terna su una ruota (5 estratti su 90)
MEDIA_ESTRATTI = 3 * 5 / 90
VAR_ESTRATTI = 3 * (5 / 90) * (85 / 90) * (87 / 89)
P_AMBO = math.comb(5, 2) / math.comb(90, 2)


def classifica_vs(righe, dim):
    """{terna: V.S. emulato} calcolato sulle sole righe passate."""
    ris, _ = timeline_r.calcola(righe, dim)
    with tempfile.TemporaryDirectory() as t:
        base, fine = Path(t) / "base.csv", Path(t) / "vs.csv"
        timeline_r.scrivi_csv(base, ris)
        with contextlib.redirect_stdout(io.StringIO()):
            vs_emulatore_v12.calcola(base, fine)
        with fine.open(encoding="utf-8-sig", newline="") as f:
            return {r["terna"]: int(r["VS_EMULATO"]) for r in csv.DictReader(f, delimiter=";")}


def firma_motore():
    return "".join(sha(BASE / n) for n in MOTORI if (BASE / n).is_file())


def file_cache(righe, dim, motore):
    testo = motore + str(dim) + repr([(str(d), n) for d, n in righe])
    return CACHE / (hashlib.sha256(testo.encode()).hexdigest()[:32] + ".json")


def lavoro(righe, dim, destinazione):
    vs = classifica_vs(righe, dim)
    tmp = Path(str(destinazione) + f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(vs), encoding="utf-8")
    os.replace(tmp, destinazione)


def calcola_tutte(compiti, stop, progresso):
    """compiti: [(chiave, righe, dim)] -> {chiave: classifica}; riusa la cache su disco."""
    CACHE.mkdir(exist_ok=True)
    motore = firma_motore()
    percorsi = {k: file_cache(r, d, motore) for k, r, d in compiti}
    mancanti = [(k, r, d) for k, r, d in compiti if not percorsi[k].is_file()]
    fatti, totale = len(compiti) - len(mancanti), len(compiti)
    progresso(fatti, totale)
    if mancanti:
        operai = max(1, min(8, (os.cpu_count() or 2) - 1))
        pool = ProcessPoolExecutor(max_workers=operai)
        try:
            futuri = [pool.submit(lavoro, r, d, percorsi[k]) for k, r, d in mancanti]
            for f in as_completed(futuri):
                if stop.is_set():
                    return None
                f.result()
                fatti += 1
                progresso(fatti, totale)
        finally:
            pool.shutdown(wait=True, cancel_futures=True)
    return {k: json.loads(p.read_text(encoding="utf-8")) for k, p in percorsi.items()}


def percentili(vs):
    ordinati = sorted(vs.values())
    primo, ultimo = {}, {}
    for i, v in enumerate(ordinati):
        primo.setdefault(v, i)
        ultimo[v] = i
    n = max(1, len(ordinati) - 1)
    return {t: (primo[v] + ultimo[v]) / 2 / n for t, v in vs.items()}


def scelta(c6, c7, regola):
    """Terna, ambo, estratto e punteggio di concordanza secondo la regola."""
    if regola == "DIM06":
        punti = percentili(c6)
    elif regola == "DIM07":
        punti = percentili(c7)
    else:
        a, b = percentili(c6), percentili(c7)
        punti = {t: (a[t] + b[t]) / 2 for t in a}
        if regola == "BASSI":
            punti = {t: 1 - v for t, v in punti.items()}
    prime = sorted(punti, key=lambda t: (-punti[t], t))[:10]
    insiemi = [set(t.split("-")) for t in prime]
    conta = lambda numeri: (sum(numeri <= s for s in insiemi),
                            sum(punti[t] for t, s in zip(prime, insiemi) if numeri <= s))
    terna = prime[0].split("-")
    ambo = max(combinations(terna, 2), key=lambda c: conta(set(c)))
    estratto = max(terna, key=lambda n: conta({n}))
    top6 = set(sorted(c6, key=lambda t: (-c6[t], t))[:10])
    top7 = set(sorted(c7, key=lambda t: (-c7[t], t))[:10])
    return dict(terna=prime[0], ambo="-".join(ambo), estratto=estratto, punti=punti[prime[0]],
                volte=conta(set(ambo))[0], comuni=len(top6 & top7))


def archivio_ac(righe, ruota):
    return [(d,{ruota: tuple(n)}) for d,n in righe]

def profilo_ritardi(righe, nums):
    """Numero di concorsi senza evento; zero se presente nell'ultimo."""
    def ritardo(target):
        target=set(target)
        for i,(_,estratti) in enumerate(reversed(righe)):
            if target <= set(estratti): return i
        return None
    ind={n:ritardo([n]) for n in nums}
    amb={q:ritardo(q) for q in combinations(nums,2)}
    ter=ritardo(nums)
    # Saturazione dichiarata: 5 concorsi individuali, 30 per ambi.
    sat=lambda v,k: min(v,k)/k if v is not None else 0.0
    si=sum(sat(v,5) for v in ind.values())/3
    sa=sum(sat(v,30) for v in amb.values())/3
    return dict(ind=ind,amb=amb,terna=ter,score=.6*si+.4*sa)

def struttura(c6,c7,righe,ruota,stop=None,dati=None):
    """Pesi fissi esplorativi; AC usa solo la ruota candidata e passato disponibile."""
    dates=[d for d,_ in righe]
    if dati is None:
        archive=archivio_ac(righe,ruota)
    else:
        maps={w:dict(rows) for w,rows in dati.items()}
        archive=[(d,{w:m[d] for w,m in maps.items() if d in m}) for d in dates]
    ac=ac_r14.analyze(archive,len(archive)-1,ruota,stop=stop)
    rows=ac['rows']; mx=max((r['score'] for r in rows),default=0)
    scores={r['n']:r['score']/mx for r in rows} if mx else {}
    fam={r['n']:r['structures'] for r in rows}
    maxfam=max(fam.values(),default=0)
    a,b=percentili(c6),percentili(c7)
    top6=set(sorted(c6,key=lambda t:(-a[t],t))[:10]); top7=set(sorted(c7,key=lambda t:(-b[t],t))[:10])
    ranked=[]
    for t in a:
        nums=tuple(map(int,t.split('-')))
        conv=len(set(nums)&set(scores)) / 3
        acs=sum(scores.get(n,0) for n in nums)/3
        pair=sum((scores.get(x,0)+scores.get(y,0))/2 for x,y in combinations(nums,2))/3
        agreement=1-abs(a[t]-b[t]); consensus=(a[t]+b[t])/2
        rit=profilo_ritardi(righe,nums)
        score=.30*consensus+.15*agreement+.25*acs+.15*conv+.15*rit['score']
        ranked.append((score,acs,conv,agreement,t,pair,consensus))
    ranked.sort(key=lambda x:(-x[0],x[4])); best=ranked[0]; nums=tuple(map(int,best[4].split('-')))
    def support(n): return scores.get(n,0)
    ambo=max(combinations(nums,2),key=lambda q:(sum(map(support,q)),tuple(-n for n in q)))
    estr=max(nums,key=lambda n:(support(n),-n))
    rit=profilo_ritardi(righe,nums)
    return dict(ritardi=rit, terna=best[4],ambo='-'.join(f'{n:02}' for n in ambo),estratto=f'{estr:02}',punti=best[0],volte=sum(set(ambo)<=set(map(int,r[4].split('-'))) for r in ranked[:10]),comuni=len(top6&top7),ac_disponibile=bool(rows),ac=best[1],conv=best[2],accordo=best[3],consenso=best[6],classifica=ranked,ac_righe=rows,dim06=min(a,key=lambda t:(-a[t],t)),dim07=min(b,key=lambda t:(-b[t],t)))

def migliore_ruota(ris):
    return min(ris,key=lambda w:(-ris[w]['punti'],-ris[w].get('ac',0),-ris[w]['comuni'],w))

def salva_r396(out,data,ris):
    out=Path(out); out.mkdir(parents=True,exist_ok=True)
    w=migliore_ruota(ris); s=ris[w]
    def write(name,fields,rows):
        with (out/name).open('w',encoding='utf-8-sig',newline='') as f:
            wr=csv.writer(f,delimiter=';'); wr.writerow(fields); wr.writerows(rows)
    write('R396_ESITO.csv',['DATA','RUOTA','TERNA','AMBO','AMBATA','SCORE','CONSENSO','AC','CONVERGENZA','ACCORDO'],[(data,w,s['terna'],s['ambo'],s['estratto'],s['punti'],s.get('consenso',''),s.get('ac',''),s.get('conv',''),s.get('accordo',''))])
    if 'classifica' in s:
        write('R396_TERNE.csv',['SCORE','AC','CONVERGENZA','ACCORDO','TERNA','SUPPORTO_AMBI','CONSENSO'],s['classifica'])
        write('R396_AC.csv',['NUMERO','SCORE','FORMULE','STRUTTURE','RUOTE_SORGENTE'],[(r['n'],r['score'],r['forms'],r['structures'],'|'.join(r['supports'])) for r in s['ac_righe']])
    return out

def esito(scelto, estrazione):
    usciti = {f"{n:02}" for n in estrazione}
    return (len(set(scelto["terna"].split("-")) & usciti),
            set(scelto["ambo"].split("-")) <= usciti,
            scelto["estratto"] in usciti)


def righe_fino(dati, ruota, data, escludi=False):
    righe = [r for r in dati[ruota] if r[0] < data or (r[0] == data and not escludi)]
    if not any(r[0] == data for r in dati[ruota]):
        raise ValueError(f"{ruota}: nessuna estrazione il {data:%d/%m/%Y}")
    return righe


def finale(dati, ruote, data, escludi, regola, stop, progresso, dimensione=None):
    dims = dimensioni(dimensione) if dimensione is not None else ((6,) if regola=="DIM06" else (7,) if regola=="DIM07" else (6,7))
    if len(dims)==1 and regola not in ("DIM06","DIM07"): raise ValueError("La regola strutturale richiede entrambe le dimensioni")
    compiti = [((w, d), righe_fino(dati, w, data, escludi), d) for w in ruote for d in dims]
    c = calcola_tutte(compiti, stop, progresso)
    if c is None:
        return None
    out={}
    for w in ruote:
        if len(dims)==1:
            d=dims[0]; a=percentili(c[w,d]); t=min(a,key=lambda t:(-a[t],t)); nums=t.split("-")
            pairs=list(combinations(nums,2)); am=max(pairs,key=lambda q:(sum(a[x] for x in a if set(q)<=set(x.split("-"))),tuple(-int(x) for x in q)))
            n=max(nums,key=lambda q:(sum(a[x] for x in a if q in x.split("-")),-int(q)))
            result=dict(terna=t,ambo="-".join(am),estratto=n,punti=a[t],comuni=0)
        else:
            result=struttura(c[w,6],c[w,7],righe_fino(dati,w,data,escludi),w,stop,dati) if regola=="STRUTTURALE" else scelta(c[w,6],c[w,7],regola)
        result["dimensioni"]=dims
        out[w]=result
    return out


def statistiche(prove):
    """prove: [(estratti della terna, ambo sì/no, estratto sì/no)]"""
    n = len(prove)
    estratti = sum(p[0] for p in prove)
    z = (estratti - n * MEDIA_ESTRATTI) / math.sqrt(n * VAR_ESTRATTI) if n else 0.0
    return dict(n=n, estratti=estratti, attesi=n * MEDIA_ESTRATTI, z=z,
                ambi=sum(p[1] for p in prove), ambi_attesi=n * P_AMBO,
                singoli=sum(p[2] for p in prove), singoli_attesi=n * 5 / 90)


def verifica_storica(dati, ruote, data, quante, stop, progresso, dimensione=None):
    """Ripete l'esito sulle ultime `quante` estrazioni con un successivo già noto."""
    if dimensione is not None and dimensioni(dimensione)!=(6,7): raise ValueError("Verifica storica multiregola richiede entrambe le dimensioni; selezionare entrambe.")
    prove = []                          # (data, ruota, righe fino a data, estrazione successiva)
    for w in ruote:
        tutte = [r for r in dati[w] if r[0] <= data]
        for i in range(max(0, len(tutte) - quante - 1), len(tutte) - 1):
            prove.append((tutte[i][0], w, tutte[:i + 1], tutte[i + 1][1]))
    date = sorted({p[0] for p in prove})
    if len(date) < 6:
        raise ValueError("Servono almeno 6 date passate per la verifica.")
    taglio = date[int(len(date) * 2 / 3)]    # primi 2/3 scelgono la regola, ultimo 1/3 la giudica
    compiti = [((w, g, d), righe, d) for g, w, righe, _ in prove for d in (6, 7)]
    c = calcola_tutte(compiti, stop, progresso)
    if c is None:
        return None
    regole_verifica = {k:v for k,v in REGOLE.items() if k not in ("R407","R408")}
    ris = {k: ([], []) for k in regole_verifica}
    for g, w, righe, dopo in prove:
        for k in regole_verifica:
            pick = struttura(c[w,g,6],c[w,g,7],righe,w,stop,dati) if k=="STRUTTURALE" else scelta(c[w,g,6],c[w,g,7],k)
            ris[k][g >= taglio].append(esito(pick,dopo))
    tavola = {k: (statistiche(a), statistiche(b)) for k, (a, b) in ris.items()}
    migliore = max(tavola, key=lambda k: tavola[k][0]["estratti"])
    return dict(tavola=tavola, migliore=migliore, taglio=taglio,
                batte_il_caso=tavola[migliore][1]["z"] >= 2)


# ---------- registro: cosa è stato scelto e com'è andato ----------
def leggi_registro():
    if not REGISTRO.is_file():
        return []
    with REGISTRO.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def registra(data, regola, scelte):
    righe = {(r["DATA"], r["RUOTA"], r["REGOLA"]): r for r in leggi_registro()}
    for w, s in scelte.items():
        # una scelta già registrata non viene riscritta
        righe.setdefault((str(data), w, regola), dict(DATA=str(data), RUOTA=w, REGOLA=regola,
                         TERNA=s["terna"], AMBO=s["ambo"], ESTRATTO=s["estratto"]))
    with REGISTRO.open("w", encoding="utf-8-sig", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=CAMPI, delimiter=";")
        wr.writeheader()
        wr.writerows(righe.values())


def controlla_registro(dati):
    """Confronta ogni scelta registrata con l'estrazione successiva della ruota."""
    prove, attesa = [], 0
    for r in leggi_registro():
        g = timeline_r.data_iso(r["DATA"])
        dopo = next((n for d, n in dati.get(r["RUOTA"], []) if d > g), None)
        if dopo is None:
            attesa += 1
        else:
            prove.append(esito(dict(terna=r["TERNA"], ambo=r["AMBO"], estratto=r["ESTRATTO"]), dopo))
    return statistiche(prove), attesa

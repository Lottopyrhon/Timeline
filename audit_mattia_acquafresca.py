"""Timeline R3.6 - audit sperimentale, Python 3.12 stdlib."""
import argparse,csv,json,re,unicodedata
from pathlib import Path
from datetime import datetime
from decimal import Decimal, InvalidOperation

def norm(s):
    return ''.join(c for c in unicodedata.normalize('NFKD',str(s)).upper() if c.isalnum() and not unicodedata.combining(c))
def number(s):
    s=str(s).strip().replace(' ','')
    if not s:return None
    if ',' in s: s=s.replace('.','').replace(',','.')
    try:return Decimal(s)
    except InvalidOperation:return None
def terna(s):
    a=[int(x) for x in re.findall(r'\d+',str(s))]
    if len(a)!=3 or len(set(a))!=3 or not all(1<=x<=90 for x in a):return None
    return tuple(sorted(a))
ALIASES={'TERNA':['TERNA','COMBINAZIONE','NUMERI'],
         'VS':['VS','VSEMULATO','VSSTIMATO','VSAUTORE'],
         'PESO':['PESOGRUPPO','PESO','EMUPESO'],
         'SP':['SPAZIALE','BLOCCHICOPERTI'],
         'TP':['TEMPORALE','SEQUENZAUSCITE'],
         'RG':['RITARDOGRUPPO','RIPETIZIONIGRUPPO'],
         'RT':['RITARDOTUTTE','RITTUTTE'],
         'RIT_AMBO':['RITARDOAMBO','RITAMBO']}
def column(fields, key):
    names={norm(f):f for f in fields}
    for alias in ALIASES[key]:
        if alias in names:return names[alias]
    return None
def read(path):
    raw=path.read_text(encoding='utf-8-sig')
    dialect=csv.Sniffer().sniff(raw[:8192],delimiters=';,\t')
    return list(csv.DictReader(raw.splitlines(),dialect=dialect))
def pick(row,key):
    c=column(row.keys(),key)
    return row.get(c,'') if c else ''
def value(row,key):
    if key in ('SP','TP'):
        prefix='S' if key=='SP' else 'T'
        names={norm(k):k for k in row.keys()}
        cols=[names.get(prefix+str(i)) for i in range(1,7)]
        if all(cols) and all(str(row[c]).strip() for c in cols):
            return ' '.join(str(int(row[c])) for c in cols)
    if key in ('VS','PESO','RG','RT','RIT_AMBO'):return number(pick(row,key))
    return ' '.join(re.findall(r'\d+',str(pick(row,key))))
def output(path,rows):
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),delimiter=';')
        w.writeheader();w.writerows(rows)
def run(folder,cases,dest,mode="NON_VERIFICATA"):
    dest.mkdir(parents=True,exist_ok=True)
    results=[]; details=[]
    for case in read(cases):
        wheel=case['RUOTA'].upper(); date=case['DATA']; dim=int(case['DIM'])
        key=datetime.strptime(date,'%d/%m/%Y').strftime('%Y%m%d')
        matches=list(folder.glob(f'{wheel}_{key}_DIM{dim:02d}_classifica.csv'))
        target=terna(case['TERNA']); ref=number(case.get('VS_ORIGINALE',''))
        base={'RUOTA':wheel,'DATA':date,'DIM':dim,'TERNA':case['TERNA'],'VS_RIFERIMENTO':str(ref) if ref is not None else '', 'MODALITA':mode}
        if len(matches)!=1:
            results.append(dict(base,STATO='CSV_MANCANTE_O_AMBIGUO',TERNE='',POS_DESC='',POS_ASC='',TOP10_DESC='',TOP10_ASC='',VS_EMULATO='',SCARTO='',ERRORE_PCT=''));continue
        rows=read(matches[0])
        if not rows or not column(rows[0],'TERNA') or not column(rows[0],'VS'):
            results.append(dict(base,STATO='COLONNE_MANCANTI',TERNE=len(rows),POS_DESC='',POS_ASC='',TOP10_DESC='',TOP10_ASC='',VS_EMULATO='',SCARTO='',ERRORE_PCT=''));continue
        valid=[(terna(pick(r,'TERNA')),value(r,'VS'),r) for r in rows]
        valid=[x for x in valid if x[0] and x[1] is not None]
        if len(valid)!=len(rows) or len({x[0] for x in valid})!=len(valid):
            raise ValueError(f'Classifica non valida o terne duplicate: {matches[0]}')
        asc=sorted(valid,key=lambda x:(x[1],x[0]))
        desc=sorted(valid,key=lambda x:(-x[1],x[0]))
        found=next((x for x in valid if x[0]==target),None)
        pa=next((i for i,x in enumerate(asc,1) if x[0]==target),None)
        pd=next((i for i,x in enumerate(desc,1) if x[0]==target),None)
        emu=found[1] if found else None
        delta=abs(emu-ref) if emu is not None and ref is not None else None
        pct=delta/abs(ref)*100 if delta is not None and ref!=0 else None
        def fmt(x):return '' if x is None else str(x)
        results.append(dict(base,STATO='OK' if found else 'TERNA_NON_TROVATA',TERNE=len(rows),POS_DESC=fmt(pd),POS_ASC=fmt(pa),TOP10_DESC=int(pd is not None and pd<=10),TOP10_ASC=int(pa is not None and pa<=10),VS_EMULATO=fmt(emu),SCARTO=fmt(delta),ERRORE_PCT=fmt(round(pct,3)) if pct is not None else ''))
        if found:
            for field in ('PESO','SP','TP','RG','RT','RIT_AMBO'):
                expected=case.get(field,'').strip()
                actual=value(found[2],field)
                exp=number(expected) if field in ('PESO','RG','RT','RIT_AMBO') else ' '.join(re.findall(r'\d+',expected))
                status='NON_FORNITO' if not expected else 'COLONNA_ASSENTE' if actual in (None,'') else 'COINCIDE' if actual==exp else 'DIFFERENTE'
                details.append(dict(base,CAMPO=field,ORIGINALE=expected,EMULATO=fmt(actual),STATO=status))
    output(dest/'AUDIT_MATTIA_ACQUAFRESCA.csv',results)
    if details:output(dest/'AUDIT_DETTAGLIO_COLONNE.csv',details)
    elif (dest/'AUDIT_DETTAGLIO_COLONNE.csv').exists(): (dest/'AUDIT_DETTAGLIO_COLONNE.csv').unlink()
    print(f'Rapporto: {dest/"AUDIT_MATTIA_ACQUAFRESCA.csv"}')
    for r in results: print(r['RUOTA'],r['DATA'],r['DIM'],r['TERNA'],r['STATO'],'posizione decrescente:',r['POS_DESC'],'errore %:',r['ERRORE_PCT'])
    return results

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--risultati',type=Path,default=Path('risultati_r35'))
    a.add_argument('--casi',type=Path,default=Path(__file__).with_name('casi_mattia_acquafresca.csv'))
    a.add_argument('--output',type=Path,default=Path('risultati_r35/AUDIT_R36'))
    a.add_argument('--archivio',type=Path,default=Path(__file__).with_name('Estrazionales lotto.txt'))
    a.add_argument('--escludi-data',action='store_true')
    a.add_argument('--forza',action='store_true')
    a.add_argument('--historico-senza-certificazione',action='store_true',help='Solo confronto storico: non certifica la modalità')
    args=a.parse_args()
    mode='NON_VERIFICATA' if args.historico_senza_certificazione else ('ESCLUSA' if args.escludi_data else 'INCLUSA')
    if not args.historico_senza_certificazione:
        from audit_cache_r361 import ensure
        for case in read(args.casi):
            path,status=ensure(args.risultati,args.archivio,case['DATA'],case['RUOTA'].upper(),int(case['DIM']),args.escludi_data,args.forza)
            print(case['RUOTA'],case['DATA'],status,flush=True)
    run(args.risultati,args.casi,args.output,mode=mode)

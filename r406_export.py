"""Esportazione dedicata alla ruota vincente; nessuna modifica al motore."""
import csv,json
from pathlib import Path
from r406_config import config

def esporta(out,data,ris,regola,escludi):
    from esito_finale import migliore_ruota
    out=Path(out);out.mkdir(parents=True,exist_ok=True); w=migliore_ruota(ris); s=ris[w]
    def write(n,head,rows):
        with (out/n).open('w',encoding='utf-8-sig',newline='') as f:
            writer=csv.writer(f,delimiter=';');writer.writerow(head);writer.writerows(rows)
    dims=s['dimensioni']; write('R406_ESITO.csv',['DATA','RUOTA','TERNA','AMBO','AMBATA','SCORE','REGOLA','DIMENSIONI','INCLUSA'],[[data,w,s['terna'],s['ambo'],s['estratto'],s['punti'],regola,'+'.join(map(str,dims)),not escludi]])
    write('R406_CONFIG.csv',['DIMENSIONE','FINESTRE','INCLUSA'],[[d,'-'.join(map(str,config(d,escludi).finestre)),not escludi] for d in dims])
    write('R406_CONFRONTO_RUOTE.csv',['RUOTA','TERNA','SCORE'],[[k,v['terna'],v['punti']] for k,v in sorted(ris.items(),key=lambda x:-x[1]['punti'])])
    if 'classifica' in s:
        rit=s['ritardi']; write('R406_TERNE_'+w+'.csv',['POS','SCORE','AC','CONVERGENZA','ACCORDO','TERNA','SUPPORTO_AMBI','CONSENSO','RITARDI'],[[i,*r,rit['score'] if i==1 else ''] for i,r in enumerate(s['classifica'],1)])
        write('R406_AC_'+w+'.csv',['NUMERO','SCORE','FORMULE','STRUTTURE','RUOTE_SORGENTE'],[[r['n'],r['score'],r['forms'],r['structures'],'|'.join(r['supports'])] for r in s['ac_righe']])
        write('R406_RITARDI_'+w+'.csv',['TIPO','NUMERI','RITARDO'],[[tipo,str(k),v] for tipo,items in [('IND',rit['ind']),('AMBO',rit['amb'])] for k,v in items.items()]+[['TERNA',s['terna'],rit['terna']]])
    return out

import unittest,datetime as dt,tempfile
from pathlib import Path
from unittest.mock import patch
import backtest_congiunto as b, timeline_r
class Test(unittest.TestCase):
 def test_data_date_rejected_by_parser_but_gui_passes_string(self):
  d=dt.date(2026,10,31); self.assertEqual(timeline_r.data_iso(d.isoformat()),d)
 def test_backtest_accetta_data_gui(self):
  d=dt.date(2026,1,1); d2=dt.date(2026,1,2)
  data={'BA':[(d,(1,2,3,4,5)),(d2,(6,7,8,9,10))]}
  for w in timeline_r.RUOTE:
   data.setdefault(w,[])
  with tempfile.TemporaryDirectory() as t,patch.object(timeline_r,'carica',return_value=(data,'sha')),patch.object(b,'audit_simmetrici',return_value=[]):
   logs=[]; r=b.run('unused',['BA'],d.isoformat(),d.isoformat(),t,progress=logs.append)
   self.assertEqual(r['errori'],1); self.assertTrue(any('Avvio' in x for x in logs))
if __name__=='__main__': unittest.main()

import tempfile,unittest,threading,csv
from pathlib import Path
from unittest.mock import patch
import apprendimento_vs_r364 as a
class Tests(unittest.TestCase):
 def test_no_refs(self):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t); logs=a.study(p,p/'out',p/'arch',threading.Event(),None,p/'missing','22/12/2026',[6,7]); self.assertTrue(any('0 date' in x for x in logs)); self.assertTrue((p/'out'/'VALIDAZIONE_VS.csv').exists())
 def test_diagnostics(self):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t)
   for d in (6,7):
    with (p/f'PA_20261222_DIM{d:02d}_classifica.csv').open('w',newline='') as f:
     w=csv.writer(f,delimiter=';'); w.writerow(['TERNA','VS']); w.writerow(['01-02-03',2500])
   logs=a.diagnostics(p,'22/12/2026',['PA'],[6,7]); self.assertTrue(any('intersezione' in x for x in logs))
if __name__=='__main__':unittest.main()

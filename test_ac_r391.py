import unittest
import ac_r14 as a
class TestAC(unittest.TestCase):
 def test_counts(self):
  _,f,g=a.formulas(a.WHEELS); self.assertEqual((len(f),g),(405900,544500))
 def test_ranks(self): self.assertEqual(a.ranks([0]*90),[50.]*90)
 def test_mod(self): self.assertEqual([a.norm(n) for n in (0,1,90,91,-1)],[90,1,90,1,89])
 def test_plan_and_oos(self):
  from datetime import date,timedelta
  ar=[(date(2026,1,1)+timedelta(days=i),{'BA':(1,2,3,4,5)}) for i in range(50)]
  r=a.analyze(ar,45,'BA',('BA',)); self.assertEqual(r['train'],[8,12,16,20,24,28,32]); self.assertEqual(r['test'],[40,41]); self.assertEqual(r['cutoff'],40)
  for d in r['rows']: self.assertLessEqual(d['oh'],d['od'])
 def test_no_future_leak(self):
  from datetime import date,timedelta
  ar=[(date(2026,1,1)+timedelta(days=i),{'BA':tuple((i+j)%90+1 for j in range(5))}) for i in range(50)]
  r=a.analyze(ar,45,'BA',('BA',)); ar[46]=(ar[46][0],{'BA':(86,87,88,89,90)}); q=a.analyze(ar,45,'BA',('BA',)); self.assertEqual(r,q)
if __name__=='__main__': unittest.main()

import unittest, datetime as dt
import eq_dim, timeline_convergenza as tc
from convergenza_engine import segnali, classifica,mod90
from algoritmica_engine import famiglie,simmetrici
class Test(unittest.TestCase):
 def test_mod(self): self.assertEqual((mod90(0),mod90(91)),(90,1))
 def test_famiglie(self):
  h=[(dt.date(2026,1,1),(1,2,3,4,5))];s=segnali(h,0,{'A':lambda h,o:[1,1,1], 'B':lambda h,o:[1]});self.assertEqual(len(s[1]),2)
 def test_futuro(self):
  h=[(dt.date(2026,12,1),(1,2,3,4,5)),(dt.date(2026,12,3),(10,20,30,40,50))];self.assertEqual(simmetrici(h,0),set())
  self.assertEqual(segnali(h,0,famiglie()),segnali(h[:1],0,famiglie()))
 def test_gruppi(self):
  ts=list(__import__('itertools').combinations(range(1,8),3));a={t:(float(i),{}) for i,t in enumerate(ts)};b=dict(a);s={1:{'A'},2:{'B'}};g=tc.gruppi(a,b,s,3);self.assertEqual(sum(map(len,g.values())),len(ts));self.assertEqual(len(set().union(*map(set,g.values()))),len(ts))
if __name__=='__main__':unittest.main()

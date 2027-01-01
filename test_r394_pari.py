import unittest
from backtest_congiunto import confronti,mostra_confronti
from timeline_convergenza import scegli,budget_comune
class Test(unittest.TestCase):
 def test_equal_budget_and_exclusions(self):
  groups={'A':[(1,2,3),(4,5,6)],'B':[(1,4,7)],'C':[(1,8,9),(2,8,9)],'D':[(10,11,12),(13,14,15)]}
  c=dict(RUOTA='BA',DATA='2026-01-01',ESITO='2026-01-02',ACTUAL={1,2,3,4,5},GROUPS=groups,Q=budget_comune(groups,10))
  z=dict(c,GROUPS=dict(groups,D=[]),Q=0)
  r=confronti([c,z],10)
  self.assertEqual(r['esclusi_zero'],1)
  self.assertEqual({v['terne'] for v in r['budget_adattivo'].values()},{1})
  self.assertEqual(r['budget_fisso']['A']['terne'],0)
  self.assertEqual(r['budget_adattivo']['A']['terne_esatte'],1)
  logs=[]; mostra_confronti([c,z],r,10,logs.append)
  self.assertTrue(any('TERNA' in x for x in logs))
 def test_no_outcome_selection(self):
  g={'A':[3,1,2],'B':[5],'C':[7],'D':[9]};self.assertEqual(scegli(g,2)['A'],[3,1])
if __name__=='__main__':unittest.main()

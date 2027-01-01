import unittest
from eq_dim import *
class TestEQ(unittest.TestCase):
 def test_equal(self):
  a={t:(float(i),{}) for i,t in enumerate(itertools.combinations(range(1,8),3))}; rows,p,e,g=analyze(a,a,strict=False)
  self.assertEqual(len(rows),35);self.assertEqual(len(e),7);self.assertEqual(g['spearman'],1);self.assertTrue(all(x['EQ_S']==100 for x in rows))
 def test_ties(self):
  a={(1,2,3):(5,{}),(1,2,4):(5,{})}; rows,p,e,g=analyze(a,a,strict=False);self.assertIsNone(g['spearman']);self.assertTrue(all(x['RANGO_DIM06']==1.5 for x in rows))
 def test_mismatch(self):
  with self.assertRaises(ValueError): analyze({(1,2,3):(1,{})},{(1,2,4):(1,{})},strict=False)
if __name__=='__main__':unittest.main()

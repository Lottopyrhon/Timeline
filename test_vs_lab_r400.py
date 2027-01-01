import unittest
from vs_lab_r400 import Components,calculate,roma_fixture,report
class TestVS(unittest.TestCase):
    def test_roma(self):
        r=roma_fixture()
        self.assertEqual((r["spatial"],r["mass"],r["temporal"],r["events"]),(179,1253,1093,207))
        self.assertEqual((r["D"],r["P"],r["K"],r["C"],r["F03"]),(1479,802,1624,145,2136))
        self.assertEqual(r["F04"],4284)
    def test_dim6(self):
        r=calculate(Components(6,(2,7,13,21,27,42),(3,11,20,38,50,67),(0,0,0),None,None))
        self.assertEqual((r["spatial"],r["mass"],r["K"]),(85,510,432))
        self.assertIsNone(r["F03"])
    def test_invalid(self):
        with self.assertRaises(ValueError):
            calculate(Components(7,(1,), (1,)*6,(1,)*3,1,1))
if __name__=="__main__": unittest.main()

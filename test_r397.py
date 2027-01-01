import unittest
from datetime import date
from esito_finale import profilo_ritardi
class TestR397(unittest.TestCase):
    def test_ritardi_distinti(self):
        r=profilo_ritardi([(date(2026,1,1),(7,31,55)),(date(2026,1,2),(7,8,9)),(date(2026,1,3),(31,10,11)),(date(2026,1,4),(55,12,13))],(7,31,55))
        self.assertEqual(list(r['ind'].values()),[2,1,0])
        self.assertEqual(r['amb'][(7,31)],3)
        self.assertEqual(r['terna'],3)
    def test_ultimo_concorso(self):
        r=profilo_ritardi([(date.today(),(7,31,55))],(7,31,55))
        self.assertEqual(r['score'],0)
if __name__=='__main__': unittest.main()

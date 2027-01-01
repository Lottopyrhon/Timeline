import unittest
from diagnostica_vs_r401 import RO, report
class TestR401(unittest.TestCase):
    def test_reference(self):
        self.assertEqual(RO[2],(11,63,64))
        self.assertEqual(RO[4],(4,11,18,26,33,141))
    def test_report_empty(self):
        self.assertIn("SHA256: abc",report("abc",[]))
if __name__=="__main__": unittest.main()

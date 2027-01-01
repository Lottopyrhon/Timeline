import tempfile, unittest
from datetime import date
from pathlib import Path
import esito_finale as e


class Tests(unittest.TestCase):
    def test_caso(self):
        s = e.statistiche([(1, False, True), (0, False, False)])
        self.assertEqual((s["n"], s["estratti"], s["singoli"]), (2, 1, 1))
        self.assertAlmostEqual(e.P_AMBO, 1 / 400.5)

    def test_esito(self):
        s = dict(terna="01-02-03", ambo="01-02", estratto="03")
        self.assertEqual(e.esito(s, (1, 2, 50, 60, 70)), (2, True, False))

    def test_scelta(self):
        vs = {"01-02-03": 30, "01-02-04": 20, "05-06-07": 10}
        self.assertEqual(e.scelta(vs, vs, "CONSENSO")["ambo"], "01-02")
        self.assertEqual(e.scelta(vs, vs, "BASSI")["terna"], "05-06-07")

    def test_solo_passato(self):
        dati = {"BA": [(date(2026, 1, d), (1, 2, 3, 4, 5)) for d in (1, 2, 3)]}
        self.assertEqual(len(e.righe_fino(dati, "BA", date(2026, 1, 2))), 2)
        self.assertEqual(len(e.righe_fino(dati, "BA", date(2026, 1, 2), True)), 1)


if __name__ == "__main__":
    unittest.main()

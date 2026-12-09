from django.test import SimpleTestCase

from . import risk


class RiskTests(SimpleTestCase):
    def test_wind_bands(self):
        self.assertEqual([risk.classify(w, 0, 0, 10000) for w in (24, 25, 35, 45, 55)], [0, 1, 2, 3, 4])

    def test_rain_and_snow_bands(self):
        self.assertEqual([risk.classify(0, r, 0, 0) for r in (0.05, 0.1, 0.25, 0.5, 1.01)], [0, 1, 2, 3, 4])
        self.assertEqual([risk.classify(0, 0, s, 0) for s in (0.4, 0.5, 1.0, 2.0, 3.1)], [0, 1, 2, 3, 4])

    def test_load_rules(self):
        self.assertEqual(risk.classify(60, 0, 0, 1000), risk.NO_TRAVEL)
        self.assertEqual(risk.classify(50, 0, 0, 30001), risk.NO_TRAVEL)
        self.assertEqual(risk.classify(50, 0, 0, 30000), risk.SEVERE)
        self.assertEqual(risk.classify(40, 0, 0, 40001), risk.SEVERE)
        self.assertEqual(risk.classify(40, 0, 0, 40000), risk.HIGH)

    def test_summary_and_ranking(self):
        cps = [{"mile": 0, "level": 3}, {"mile": 10, "level": 0}]
        s = risk.summarize(cps, 30)
        self.assertEqual((s["severe_miles"], s["avg_risk"]), (10, 1.0))
        a = {"summary": {**s}, "duration_h": 9}
        b = {"summary": {**s, "severe_miles": 0}, "duration_h": 12}
        self.assertEqual(min([a, b], key=risk.rank_key), b)

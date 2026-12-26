from datetime import date
import unittest

from goldmate.core import Problem, money, next_due, quote, schedule


class Rules(unittest.TestCase):
    def test_screenshot(self):
        self.assertEqual(quote(money(10)), {
            "total_inr": "10.00", "net_inr": "9.71", "gst_inr": "0.29",
            "price_inr_g": "12734.41", "grams": "0.0007", "simulated": True})

    def test_tax_and_weight(self):
        q = quote(money("333.33"))
        self.assertEqual((q["net_inr"], q["gst_inr"], q["grams"]), ("323.62","9.71","0.0254"))

    def test_bounds(self):
        for x in ("-1","NaN","Infinity","9.99","100000.01","10.005","0.5"):
            with self.subTest(x=x), self.assertRaises(Problem):
                money(x)

    def test_anchor_survives_short_month(self):
        for year, last in ((2027,28),(2028,29)):
            feb = next_due(date(year,1,31), "monthly", 31)
            self.assertEqual(feb, date(year,2,last))
            self.assertEqual(next_due(feb,"monthly",31), date(year,3,31))

    def test_calendar(self):
        d = date(2026,12,26)
        self.assertEqual(schedule(d,"monthly",day=5)["first"], "2027-01-05")
        self.assertEqual(next_due(d,"weekly",1), date(2027,1,2))
        with self.assertRaises(Problem):
            schedule(d,"daily","2026-12-25")

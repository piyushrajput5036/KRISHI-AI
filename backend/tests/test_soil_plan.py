import unittest
from backend.services.soil_plan import build_plan, suitability, LIMITS, ACRE_HA

LOW = dict(nitrogen=200, phosphorus=8, potassium=100, organic_carbon=0.3, ph=7.2, ec=0.4, zinc=0.2)
GOOD = dict(nitrogen=300, phosphorus=18, potassium=200, organic_carbon=0.8, ph=7.0, ec=0.4,
            sulphur=15, zinc=1, iron=8, copper=1, manganese=4, boron=1)

def plan(v, crop="Wheat"):
    return build_plan(v, crop, "Uttar Pradesh", 2.0, "2026-11-10", 10, [])

class SoilPlanTest(unittest.TestCase):
    def test_scores_add_up(self):
        for v in (LOW, GOOD):
            s = suitability(v)
            self.assertEqual(sum(f["max_score"] for f in s["factors"]), 100)
            self.assertEqual(sum(f["score"] for f in s["factors"]), s["score"])
        self.assertEqual(suitability(GOOD)["score"], 100)
        self.assertEqual(suitability({"ph": 7})["label"], "Insufficient data")

    def test_healthy_has_no_cards(self):
        self.assertEqual(plan(GOOD)["cards"], [])

    def test_nutrient_balance_and_area(self):
        f = plan(LOW)["fertilizer"]
        share = {"urea": 0.46, "dap": 0.18}
        n = sum(i["kg_per_ha"] * share.get(i["product"], 0) for i in f["items"])
        self.assertAlmostEqual(n, 187.5, delta=0.2)
        for i in f["items"]:
            self.assertAlmostEqual(i["total_kg"], i["kg_per_ha"] * ACRE_HA * 2, delta=0.2)

    def test_no_dose_when_unreliable(self):
        self.assertFalse(plan(LOW, "Rice")["fertilizer"]["available"])
        self.assertFalse(plan({"ph": 7})["fertilizer"]["available"])

if __name__ == "__main__":
    unittest.main()

"""Soil improvement plan: pure functions, no third-party dependencies.
Sources:
 - Wheat NPK dose and splits: ICAR-IIWBR advisory, Nov 2024 (NWPZ/NEPZ, irrigated).
 - Rating limits: Soil Health Card limits as summarised by ICRIER 'Healing Soils in India'.
 - Zinc / manganese: ICAR-DWR 'Wheat Cultivation in India' pocket guide (EB-52).
 - +/-25% soil-test adjustment: common soil-lab convention (not UP-verified).
"""
from datetime import date

ACRE_HA = 0.404686
# key: (label, unit, low_below, high_above, weight)
LIMITS = {
    "nitrogen": ("Nitrogen", "kg/ha", 280, 560, 15),
    "phosphorus": ("Phosphorus", "kg/ha", 10, 25, 10),
    "potassium": ("Potassium", "kg/ha", 120, 280, 10),
    "organic_carbon": ("Organic Carbon", "%", 0.5, None, 15),
    "ph": ("pH", "", 6.5, 7.5, 20),
    "ec": ("EC", "dS/m", None, 1.0, 10),
    "sulphur": ("Sulphur", "ppm", 10, None, 4),
    "zinc": ("Zinc", "ppm", 0.6, None, 5),
    "iron": ("Iron", "ppm", 4.5, None, 3),
    "copper": ("Copper", "ppm", 0.2, None, 2),
    "manganese": ("Manganese", "ppm", 2.0, None, 3),
    "boron": ("Boron", "ppm", 0.5, None, 3),
}
ZONE_STATES = {"uttar pradesh", "punjab", "haryana", "bihar", "jharkhand", "west bengal"}


def classify(key, value):
    if value is None or value < 0 or (key == "ph" and value > 14):
        return "UNAVAILABLE"
    _, _, low, high, _ = LIMITS[key]
    if low is not None and value < low:
        return "LOW"
    if high is not None and value > high:
        return "HIGH"
    return "GOOD"


def _fraction(key, value):
    status = classify(key, value)
    if status == "GOOD" or (status == "HIGH" and key in ("nitrogen", "phosphorus", "potassium")):
        return 1.0
    _, _, low, high, _ = LIMITS[key]
    if key == "ph":
        gap = (low - value) if value < low else (value - high)
        return max(0.0, 1 - gap / 2)
    if status == "LOW":
        return value / low
    return max(0.0, 1 - (value - high) / (3 * high))


def suitability(values):
    """Weights of measured parameters are rescaled to total exactly 100."""
    keys = [k for k in LIMITS if classify(k, values.get(k)) != "UNAVAILABLE"]
    total = sum(LIMITS[k][4] for k in keys)
    if total < 50:
        return {"score": 0, "label": "Insufficient data", "factors": []}
    raw = {k: LIMITS[k][4] * 100 / total for k in keys}
    maxes = {k: int(raw[k]) for k in keys}
    for k in sorted(keys, key=lambda k: raw[k] - maxes[k], reverse=True)[: 100 - sum(maxes.values())]:
        maxes[k] += 1
    factors = [{"parameter": LIMITS[k][0], "score": round(maxes[k] * _fraction(k, values[k])),
                "max_score": maxes[k], "status": classify(k, values[k]),
                "reason": f"Measured {values[k]} {LIMITS[k][1]}".strip()} for k in keys]
    score = sum(f["score"] for f in factors)
    label = "Good" if score >= 75 else "Moderate" if score >= 50 else "Poor"
    return {"score": score, "label": label, "factors": factors}


# key: (action, organic option, product id, kg/ha, method, timing, crop impact)
ADVICE = {
    "nitrogen": ("Apply split nitrogen (see calculator).", "FYM, compost, green manure", None, None, "Broadcast with irrigation", "Basal, 1st and 2nd irrigation", "Fewer tillers, pale leaves"),
    "phosphorus": ("Apply phosphorus at sowing (see calculator).", "FYM, PSB biofertiliser", None, None, "Drill below seed", "At sowing", "Weak roots, delayed growth"),
    "potassium": ("Apply potash at sowing (see calculator).", "Retain crop residue", None, None, "Basal", "At sowing", "Lodging, lower stress tolerance"),
    "organic_carbon": ("Build organic matter.", "Green manure, residue incorporation", "fym", 10000, "Spread and incorporate", "2-3 weeks before sowing", "Poor water and nutrient holding"),
    "zinc": ("Apply zinc sulphate (21% Zn).", "FYM", "zinc_sulphate", 25, "Soil application; 0.5% spray if crop is standing", "At sowing, once a year", "Chlorosis, stunting"),
    "manganese": ("Spray 0.5% manganese sulphate.", "FYM", "manganese_sulphate", 2.5, "Foliar, 500 L water/ha, per spray", "Before first irrigation, clear day", "Interveinal yellowing"),
    "sulphur": ("Use a sulphur source (gypsum, SSP or wettable sulphur). Ask your lab for the dose.", "FYM", None, None, "Soil application", "Sowing or before 1st irrigation", "Yellow young leaves"),
    "iron": ("Confirm with a lab; foliar ferrous sulphate if symptoms show.", "FYM", None, None, "Foliar", "When chlorosis appears", "Yellow young leaves"),
    "boron": ("Ask your lab for a dose. Excess boron is toxic.", "FYM", None, None, "As advised", "Before flowering", "Poor grain set"),
    "copper": ("Ask your lab for a dose.", "FYM", None, None, "As advised", "As advised", "Twisted leaf tips"),
}
# Government MRP references checked December 2026; other prices are entered by the farmer.
PRICES = {"urea": 5.92, "dap": 27.0}


def _qty(product, kg_ha, acres, when):
    return {"product": product, "when": when, "kg_per_ha": round(kg_ha, 1),
            "kg_per_acre": round(kg_ha * ACRE_HA, 1), "total_kg": round(kg_ha * ACRE_HA * acres, 1),
            "price_per_kg": PRICES.get(product)}


def fertilizer_plan(values, crop, state, acres, sowing_date):
    missing = [k for k in ("nitrogen", "phosphorus", "potassium") if classify(k, values.get(k)) == "UNAVAILABLE"]
    if (crop or "").lower() != "wheat" or (state or "").lower() not in ZONE_STATES or missing or not acres or acres <= 0:
        why = "Exact dosage needs wheat in the north-west/north-east plains, farm area and N, P, K values."
        return {"available": False, "reason": why, "items": []}
    try:
        sown = date.fromisoformat(sowing_date)
        late = sown.month == 12 or (sown.month == 11 and sown.day > 20)
    except (TypeError, ValueError):
        return {"available": False, "reason": "A valid sowing date is needed.", "items": []}
    base = {"nitrogen": 120 if late else 150, "phosphorus": 60, "potassium": 40}
    factor = {"LOW": 1.25, "GOOD": 1.0, "HIGH": 0.75}
    n, p, k = (base[x] * factor[classify(x, values[x])] for x in base)
    dap = p / 0.46
    basal_urea = max(0, n / 3 - dap * 0.18) / 0.46
    split_urea = (n - dap * 0.18 - basal_urea * 0.46) / 2 / 0.46
    items = [_qty("dap", dap, acres, "At sowing"), _qty("mop", k / 0.6, acres, "At sowing")]
    if basal_urea:
        items.append(_qty("urea", basal_urea, acres, "At sowing"))
    items += [_qty("urea", split_urea, acres, w) for w in ("1st irrigation (20-25 days)", "2nd irrigation")]
    return {"available": True, "items": items,
            "nutrients_kg_ha": {"N": n, "P2O5": p, "K2O": k},
            "method": f"ICAR-IIWBR {'late' if late else 'timely'}-sown irrigated dose {base['nitrogen']}:60:40, "
                      "adjusted +25% (low) / -25% (high) from your soil rating. N supplied by DAP is deducted from urea. "
                      "Assumes irrigation. Subtract anything you have already applied."}


def weather_advice(forecast):
    if not forecast:
        return {"good_days": [], "note": "Forecast unavailable. Check weather before applying."}
    def wet(d):
        mm, prob = d.get("precipitation_mm") or 0, d.get("rain_probability_pct") or 0
        return mm >= 10 or (mm >= 2.5 and prob >= 60)
    good = [d["date"] for i, d in enumerate(forecast[:-1]) if not wet(d) and not wet(forecast[i + 1])]
    rainy = [d["date"] for d in forecast if wet(d)]
    note = (f"Rain expected on {', '.join(rainy)}: postpone near these dates to avoid leaching and runoff."
            if rainy else "No significant rain forecast. Irrigate as scheduled when top-dressing.")
    return {"good_days": good, "note": note + " Soil moisture is not measured; check the field."}


def build_plan(values, crop, state, acres, sowing_date, days_after_sowing, forecast):
    cards = []
    for key, advice in ADVICE.items():
        value = values.get(key)
        if classify(key, value) != "LOW":
            continue
        label, unit, low, high, _ = LIMITS[key]
        severe = value < low * 0.5
        action, organic, product, rate, method, timing, impact = advice
        cards.append({"key": key, "name": label, "value": value, "unit": unit,
                      "target": f"{low}-{high}" if high else f"at least {low}",
                      "severity": "Severe" if severe else "Moderate",
                      "priority": "High" if severe or key in ("nitrogen", "zinc") else "Medium",
                      "action": action, "organic": organic, "method": method, "timing": timing, "impact": impact,
                      "quantity": _qty(product, rate, acres, timing) if product and acres else None})
    ph, ec = values.get("ph"), values.get("ec")
    warnings = []
    if classify("ph", ph) != "GOOD" and ph is not None:
        warnings.append(f"pH {ph} is outside 6.5-7.5. Get a lime or gypsum requirement test before amending.")
    if classify("ec", ec) == "HIGH":
        warnings.append(f"EC {ec} dS/m is high. Check drainage and irrigation water quality.")
    cards.sort(key=lambda c: (c["priority"] != "High", c["severity"] != "Severe"))
    return {"cards": cards, "warnings": warnings,
            "missing": [LIMITS[k][0] for k in LIMITS if classify(k, values.get(k)) == "UNAVAILABLE"],
            "fertilizer": fertilizer_plan(values, crop, state, acres, sowing_date),
            "season_note": "This crop is past the top-dressing window: use these doses for the next wheat crop, do not apply now."
                           if days_after_sowing > 50 else None,
            "weather": weather_advice(forecast), "suitability": suitability(values)}

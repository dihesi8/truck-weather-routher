LOW, MODERATE, HIGH, SEVERE, NO_TRAVEL = range(5)


def wind_level(mph):
    return sum(mph >= b for b in (25, 35, 45, 55))


def rain_level(inches_per_hr):
    if inches_per_hr > 1.0:
        return NO_TRAVEL
    return sum(inches_per_hr >= b for b in (0.10, 0.25, 0.50))


def snow_level(inches_per_hr):
    if inches_per_hr > 3.0:
        return NO_TRAVEL
    return sum(inches_per_hr >= b for b in (0.5, 1.0, 2.0))


def classify(wind_mph, rain, snow, load_lb):
    wind = wind_level(wind_mph)
    if 45 <= wind_mph < 55 and load_lb > 30000:
        wind = NO_TRAVEL
    elif 35 <= wind_mph < 45 and load_lb > 40000:
        wind = SEVERE
    return max(wind, rain_level(rain), snow_level(snow))


def summarize(checkpoints, total_miles):
    # a checkpoint covers the miles from itself to the next one
    miles = [0.0] * 5
    for i, cp in enumerate(checkpoints):
        end = checkpoints[i + 1]["mile"] if i + 1 < len(checkpoints) else total_miles
        miles[cp["level"]] += max(end - cp["mile"], 0)
    covered = sum(miles) or 1
    return {
        "miles_by_level": [round(m, 1) for m in miles],
        "no_travel_miles": round(miles[NO_TRAVEL], 1),
        "severe_miles": round(miles[SEVERE], 1),
        "high_miles": round(miles[HIGH], 1),
        "avg_risk": round(sum(i * m for i, m in enumerate(miles)) / covered, 3),
    }


def rank_key(route):
    s = route["summary"]
    return (s["no_travel_miles"], s["severe_miles"], s["high_miles"], s["avg_risk"], route["duration_h"])

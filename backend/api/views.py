import json
from datetime import datetime, timedelta, timezone

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from . import risk, services

INTERVALS = (10, 25, 50)


def health(request):
    return JsonResponse({"ok": True})


def _hour(series, i):
    i = min(max(i, 0), len(series[0]) - 1)
    return [(s[i] or 0) for s in series]


def build_route(idx, route, interval, weather, start, dep, load_lb):
    points, total = services.sample_route(route, interval)
    base = int((dep - start).total_seconds() // 3600)
    for cp in points:
        eta = dep + timedelta(hours=route["duration_h"] * cp["mile"] / max(total, 0.1))
        series = weather[(round(cp["lat"], 2), round(cp["lng"], 2))]
        wind, rain, snow = _hour(series, round((eta - start).total_seconds() / 3600))
        cp.update(eta=eta.isoformat(), wind=round(wind, 1), rain=round(rain, 2), snow=round(snow, 2),
                  level=risk.classify(wind, rain, snow, load_lb))
        # risk at this point for each of the 48 hours after departure (heatmap slider)
        cp["forecast"] = [risk.classify(*_hour(series, base + h), load_lb) for h in range(services.HOURS_AHEAD + 1)]
    return {"id": idx, "label": f"Route {chr(65 + idx)}", "distance_mi": round(total, 1),
            "duration_h": round(route["duration_h"], 2), "arrival": (dep + timedelta(hours=route["duration_h"])).isoformat(),
            "geometry": [[round(a, 5), round(b, 5)] for a, b in route["coords"][:: max(1, len(route["coords"]) // 1500)]],
            "checkpoints": points, "summary": risk.summarize(points, total)}


@csrf_exempt
@require_POST
def analyze(request):
    try:
        body = json.loads(request.body)
        interval = int(body.get("interval", 25))
        load_lb = float(body["load_lb"])
        dep = datetime.fromisoformat(body["departure"].replace("Z", "+00:00")).astimezone(timezone.utc)
        if interval not in INTERVALS or load_lb < 0:
            raise ValueError
    except (KeyError, ValueError, TypeError):
        return JsonResponse({"error": "Provide origin, destination, departure (ISO), load_lb >= 0 and interval 10/25/50."}, status=400)
    try:
        o, d = services.geocode(body["origin"]), services.geocode(body["destination"])
        raw = services.get_routes((o["lat"], o["lng"]), (d["lat"], d["lng"]))
        longest = max(r["duration_h"] for r in raw)
        start = dep.replace(minute=0, second=0, microsecond=0)
        sampled = [services.sample_route(r, interval)[0] for r in raw]
        pts = [(p["lat"], p["lng"]) for s in sampled for p in s]
        weather = services.fetch_weather(pts, start, int(longest) + services.HOURS_AHEAD + 2)
        routes = [build_route(i, r, interval, weather, start, dep, load_lb) for i, r in enumerate(raw)]
    except services.ApiError as exc:
        return JsonResponse({"error": str(exc)}, status=502)
    except (KeyError, IndexError):
        return JsonResponse({"error": "Weather data is unavailable for that departure time (forecast covers ~16 days)."}, status=422)
    best = min(routes, key=risk.rank_key)
    for r in routes:
        r["recommended"] = r is best
    return JsonResponse({"origin": o, "destination": d, "routes": routes, "recommended_id": best["id"],
                         "note": None if len(routes) == 3 else f"Only {len(routes)} distinct route(s) available for this trip."})

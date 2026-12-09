import math
from urllib.parse import urlparse
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import requests
from django.core.cache import cache

HEADERS = {"User-Agent": "weather-aware-truck-routing/1.0 (assessment)"}
M_PER_MILE = 1609.344
OSRM = "https://router.project-osrm.org/route/v1/driving/"
HOURS_AHEAD = 48


class ApiError(Exception):
    pass


def _host(url):
    return urlparse(url).hostname


def _get(url, **kw):
    try:
        r = requests.get(url, headers=HEADERS, timeout=25, **kw)
    except requests.RequestException as exc:
        raise ApiError(f"Could not reach {_host(url)}: {exc}") from exc
    if r.status_code != 200:
        raise ApiError(f"{_host(url)} returned {r.status_code}")
    try:
        return r.json()
    except ValueError:
        raise ApiError(f"{_host(url)} sent an unexpected response: {r.text[:80]!r}") from None


def geocode(query):
    key = "geo:" + query.strip().lower()
    hit = cache.get(key)
    if hit:
        return hit
    place = query.split(",")[0].strip()
    found = _get("https://geocoding-api.open-meteo.com/v1/search", params={"name": place, "count": 1, "language": "en"})
    result = (found.get("results") or [None])[0]
    if result:
        name = ", ".join(filter(None, [result["name"], result.get("admin1"), result.get("country")]))
        out = {"lat": result["latitude"], "lng": result["longitude"], "name": name}
    else:
        data = _get("https://nominatim.openstreetmap.org/search", params={"q": query, "format": "json", "limit": 1})
        if not data:
            raise ApiError(f"Could not find a location for '{query}'.")
        out = {"lat": float(data[0]["lat"]), "lng": float(data[0]["lon"]), "name": data[0]["display_name"]}
    cache.set(key, out, 86400)
    return out


def haversine_miles(a, b):
    (lat1, lng1), (lat2, lng2) = a, b
    p1, p2 = math.radians(lat1), math.radians(lat2)
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lng2 - lng1) / 2) ** 2
    return 2 * 3958.8 * math.asin(math.sqrt(h))


def _osrm(points, alternatives):
    coords = ";".join(f"{lng},{lat}" for lat, lng in points)
    data = _get(OSRM + coords, params={"overview": "full", "geometries": "geojson", "alternatives": "true" if alternatives else "false"})
    if data.get("code") != "Ok":
        raise ApiError("No drivable route found between those places.")
    return [{"distance_mi": r["distance"] / M_PER_MILE, "duration_h": r["duration"] / 3600,
             "coords": [(lat, lng) for lng, lat in r["geometry"]["coordinates"]]} for r in data["routes"]]


def _is_new(route, others):
    return all(abs(route["distance_mi"] - o["distance_mi"]) / o["distance_mi"] > 0.015 for o in others)


def get_routes(origin, dest, want=3):
    routes = _osrm([origin, dest], True)[:want]
    base = routes[0]
    mid = ((origin[0] + dest[0]) / 2, (origin[1] + dest[1]) / 2)
    dlat, dlng = dest[0] - origin[0], dest[1] - origin[1]
    for frac in (0.12, -0.12, 0.25, -0.25):
        if len(routes) >= want:
            break
        via = (mid[0] - dlng * frac, mid[1] + dlat * frac)
        try:
            cand = _osrm([origin, via, dest], False)[0]
        except ApiError:
            continue
        if cand["duration_h"] < base["duration_h"] * 1.7 and _is_new(cand, routes):
            routes.append(cand)
    return routes


def sample_route(route, interval_mi):
    pts, cum = route["coords"], [0.0]
    for a, b in zip(pts, pts[1:]):
        cum.append(cum[-1] + haversine_miles(a, b))
    total, out, target, j = cum[-1], [], 0.0, 0
    while target < total:
        while j < len(pts) - 2 and cum[j + 1] < target:
            j += 1
        seg = (cum[j + 1] - cum[j]) or 1e-9
        t = min(max((target - cum[j]) / seg, 0), 1)
        out.append({"mile": round(target, 1), "lat": pts[j][0] + t * (pts[j + 1][0] - pts[j][0]),
                    "lng": pts[j][1] + t * (pts[j + 1][1] - pts[j][1])})
        target += interval_mi
    out.append({"mile": round(total, 1), "lat": pts[-1][0], "lng": pts[-1][1]})
    return out, total


def _chunk_weather(chunk, start_hour, end_hour):
    params = {"latitude": ",".join(str(p[0]) for p in chunk), "longitude": ",".join(str(p[1]) for p in chunk),
              "hourly": "wind_speed_10m,rain,snowfall", "wind_speed_unit": "mph", "precipitation_unit": "inch",
              "timezone": "UTC", "start_hour": start_hour, "end_hour": end_hour}
    data = _get("https://api.open-meteo.com/v1/forecast", params=params)
    data = data if isinstance(data, list) else [data]
    return {p: (d["hourly"]["wind_speed_10m"], d["hourly"]["rain"], d["hourly"]["snowfall"]) for p, d in zip(chunk, data)}


def fetch_weather(points, start, hours):
    end = start + timedelta(hours=hours)
    fmt = "%Y-%m-%dT%H:00"
    s, e = start.strftime(fmt), end.strftime(fmt)
    keys = {(round(la, 2), round(ln, 2)) for la, ln in points}
    result, missing = {}, []
    for k in keys:
        hit = cache.get(f"wx:{k}:{s}:{e}")
        result[k] = hit
        if hit is None:
            missing.append(k)
    chunks = [missing[i:i + 50] for i in range(0, len(missing), 50)]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for part in pool.map(lambda c: _chunk_weather(c, s, e), chunks):
            for k, series in part.items():
                result[k] = series
                cache.set(f"wx:{k}:{s}:{e}", series, 900)
    return result

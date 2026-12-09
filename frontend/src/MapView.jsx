import { memo, useEffect } from "react";
import { MapContainer, TileLayer, Polyline, CircleMarker, Popup, useMap } from "react-leaflet";
import { COLORS, LEVELS, fmtTime } from "./api";

function Fit({ routes }) {
  const map = useMap();
  useEffect(() => {
    const pts = routes.flatMap((r) => r.geometry);
    if (pts.length) map.fitBounds(pts, { padding: [40, 40] });
  }, [routes, map]);
  return null;
}

const Heat = memo(function Heat({ routes, hour }) {
  return routes.flatMap((r) =>
    r.checkpoints.map((c, i) => (
      <CircleMarker key={`${r.id}-${i}`} center={[c.lat, c.lng]} radius={22} interactive={false}
        pathOptions={{ stroke: false, fillColor: COLORS[c.forecast[hour]], fillOpacity: c.forecast[hour] ? 0.3 : 0.12 }} />
    ))
  );
});

export default function MapView({ data, selectedId, onSelect, heat, hour }) {
  const sel = data?.routes.find((r) => r.id === selectedId);
  return (
    <MapContainer center={[39, -98]} zoom={4} preferCanvas className="map">
      <TileLayer attribution="&copy; OpenStreetMap contributors" url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
      {data && <Fit routes={data.routes} />}
      {data?.routes.map((r) => (
        <Polyline key={r.id} positions={r.geometry} eventHandlers={{ click: () => onSelect(r.id) }}
          pathOptions={{ color: r.id === selectedId ? "#14213d" : "#6b7a99", weight: r.id === selectedId ? 6 : 4, opacity: r.id === selectedId ? 0.95 : 0.55, dashArray: r.recommended ? null : "8 8" }} />
      ))}
      {data && heat && <Heat routes={data.routes} hour={hour} />}
      {sel?.checkpoints.map((c, i) => (
        <CircleMarker key={i} center={[c.lat, c.lng]} radius={7} pathOptions={{ color: "#fff", weight: 2, fillColor: COLORS[c.level], fillOpacity: 1 }}>
          <Popup>
            <b>Mile {Math.round(c.mile)}</b> · {LEVELS[c.level]}<br />ETA {fmtTime(c.eta)}<br />
            Wind {c.wind} mph · Rain {c.rain} in/hr · Snow {c.snow} in/hr
          </Popup>
        </CircleMarker>
      ))}
    </MapContainer>
  );
}

import { useMemo, useState } from "react";
import MapView from "./MapView";
import { COLORS, LEVELS, fetchRoutes, fmtDur, fmtTime } from "./api";

const localNow = () => { const d = new Date(Date.now() - new Date().getTimezoneOffset() * 6e4); return d.toISOString().slice(0, 16); };

function RouteCard({ r, active, onClick }) {
  const s = r.summary, total = r.distance_mi || 1;
  return (
    <button className={`card ${active ? "active" : ""}`} onClick={onClick}>
      <div className="row"><b>{r.label}</b>{r.recommended && <span className="badge">Recommended</span>}</div>
      <div className="muted">{Math.round(r.distance_mi)} mi · {fmtDur(r.duration_h)} · arrive {fmtTime(r.arrival)}</div>
      <div className="bar">{s.miles_by_level.map((m, i) => <i key={i} style={{ width: `${(m / total) * 100}%`, background: COLORS[i] }} />)}</div>
      <div className="muted">
        {s.no_travel_miles > 0 && <>No-travel {s.no_travel_miles} mi · </>}Severe {s.severe_miles} mi · High {s.high_miles} mi · Avg risk {s.avg_risk.toFixed(2)}
      </div>
    </button>
  );
}

export default function App() {
  const [form, setForm] = useState({ origin: "", destination: "", departure: localNow(), load_lb: 40000, interval: 25 });
  const [data, setData] = useState(null);
  const [sel, setSel] = useState(0);
  const [heat, setHeat] = useState(true);
  const [hour, setHour] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });
  const route = useMemo(() => data?.routes.find((r) => r.id === sel), [data, sel]);

  async function submit(e) {
    e.preventDefault(); setBusy(true); setError("");
    try {
      const res = await fetchRoutes({ ...form, load_lb: Number(form.load_lb), interval: Number(form.interval), departure: new Date(form.departure).toISOString() });
      setData(res); setSel(res.recommended_id); setHour(0);
    } catch (err) { setError(err.message); } finally { setBusy(false); }
  }

  return (
    <div className="app">
      <aside>
        <h1>Storm Lane</h1>
        <form onSubmit={submit}>
          <label>Origin<input required value={form.origin} onChange={set("origin")} placeholder="Dallas, TX" /></label>
          <label>Destination<input required value={form.destination} onChange={set("destination")} placeholder="Denver, CO" /></label>
          <label>Departure<input required type="datetime-local" value={form.departure} onChange={set("departure")} /></label>
          <div className="two">
            <label>Load (lb)<input required type="number" min="0" value={form.load_lb} onChange={set("load_lb")} /></label>
            <label>Sample every<select value={form.interval} onChange={set("interval")}>{[10, 25, 50].map((n) => <option key={n} value={n}>{n} mi</option>)}</select></label>
          </div>
          <button className="go" disabled={busy}>{busy ? "Checking weather along 3 routes…" : "Find safest route"}</button>
        </form>
        {error && <p className="error" role="alert">{error}</p>}
        {data?.note && <p className="muted">{data.note}</p>}
        {data?.routes.map((r) => <RouteCard key={r.id} r={r} active={r.id === sel} onClick={() => setSel(r.id)} />)}
        {route && (
          <details open>
            <summary>Checkpoints · {route.label}</summary>
            <table><tbody>
              {route.checkpoints.map((c, i) => (
                <tr key={i}><td>{Math.round(c.mile)} mi</td><td>{fmtTime(c.eta)}</td><td>{c.wind} mph</td>
                  <td><span className="dot" style={{ background: COLORS[c.level] }} />{LEVELS[c.level]}</td></tr>
              ))}
            </tbody></table>
          </details>
        )}
      </aside>
      <main>
        <MapView data={data} selectedId={sel} onSelect={setSel} heat={heat} hour={hour} />
        <div className="slider">
          <label><input type="checkbox" checked={heat} onChange={(e) => setHeat(e.target.checked)} /> Weather heatmap</label>
          <input type="range" min="0" max="48" value={hour} disabled={!data || !heat} onChange={(e) => setHour(+e.target.value)} aria-label="Forecast hour" />
          <span>{data ? `${fmtTime(new Date(new Date(form.departure).getTime() + hour * 36e5).toISOString())} (+${hour}h)` : "+0h"}</span>
          <span className="legend">{LEVELS.map((l, i) => <em key={l}><span className="dot" style={{ background: COLORS[i] }} />{l}</em>)}</span>
        </div>
      </main>
    </div>
  );
}

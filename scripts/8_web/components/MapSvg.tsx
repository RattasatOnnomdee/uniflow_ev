"use client";
import { STOPS, NO_PASSENGER, stopName, type Route } from "@/lib/data";

const W = 640, H = 420, PAD = 24;
const ids = Object.keys(STOPS).filter((s) => !NO_PASSENGER.has(s));
const lats = ids.map((s) => STOPS[s].lat), lons = ids.map((s) => STOPS[s].lon);
const k = Math.cos((14.07 * Math.PI) / 180);
const minX = Math.min(...lons) * k, maxX = Math.max(...lons) * k, minY = Math.min(...lats), maxY = Math.max(...lats);
const scale = Math.min((W - 2 * PAD) / (maxX - minX), (H - 2 * PAD) / (maxY - minY));
const offX = (W - (maxX - minX) * scale) / 2, offY = (H - (maxY - minY) * scale) / 2;

export function xy(id: string): [number, number] {
  const s = STOPS[id];
  return [offX + (s.lon * k - minX) * scale, H - (offY + (s.lat - minY) * scale)];
}

/** Schematic map: stops at their real positions, routes drawn stop to stop (straight lines, not the road). */
export default function MapSvg({ routes, highlight, focusStop }: { routes: Route[]; highlight?: string | null; focusStop?: string | null }) {
  const shown = highlight ? routes.filter((r) => r.id === highlight) : routes;
  const used = new Set(shown.flatMap((r) => r.path));
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="map" role="img" aria-label="แผนภาพเส้นทาง">
      {ids.map((s) => {
        const [x, y] = xy(s);
        return <circle key={s} cx={x} cy={y} r={2} className="map-stop-dim" />;
      })}
      {shown.map((r) => {
        const pts = r.path.filter((s) => STOPS[s]).map(xy);
        pts.push(pts[0]); // loop back to the first stop (empty)
        return (
          <polyline
            key={r.id}
            points={pts.map((p) => p.join(",")).join(" ")}
            fill="none"
            stroke={r.color}
            strokeWidth={highlight ? 3.5 : 2}
            strokeOpacity={highlight ? 0.95 : 0.55}
            strokeLinejoin="round"
          />
        );
      })}
      {[...used].filter((s) => STOPS[s] && !NO_PASSENGER.has(s)).map((s) => {
        const [x, y] = xy(s);
        const f = s === focusStop;
        return (
          <g key={s}>
            <circle cx={x} cy={y} r={f ? 7 : 4} className={f ? "map-stop-focus" : "map-stop"} />
            {(highlight || f) && (
              <text x={x + 7} y={y - 6} className="map-label">
                {stopName(s)}
              </text>
            )}
          </g>
        );
      })}
    </svg>
  );
}

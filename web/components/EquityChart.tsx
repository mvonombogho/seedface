"use client";
import { useEffect, useMemo, useRef, useState } from "react";

export type Series = { name: string; label: string; color: string; dashed?: boolean; points: [string, number][] };

const PAD = { l: 50, r: 10, t: 12, b: 26 };

const toTime = (d: string) => Date.parse(d + "T00:00:00Z");

function money(v: number): string {
  if (v >= 1e6) return `$${(v / 1e6).toFixed(v >= 1e7 ? 0 : 1)}M`;
  if (v >= 1e3) return `$${(v / 1e3).toFixed(v >= 1e4 ? 0 : 1)}k`;
  return `$${v.toFixed(0)}`;
}

function logTicks(min: number, max: number): number[] {
  const out: number[] = [];
  for (let e = Math.floor(Math.log10(min)); e <= Math.ceil(Math.log10(max)); e++) {
    for (const m of [1, 2, 5]) {
      const v = m * 10 ** e;
      if (v >= min * 0.98 && v <= max * 1.02) out.push(v);
    }
  }
  return out.length > 7 ? out.filter((v) => /^1|^5/.test(String(v))) : out;
}

function nearest(points: [string, number][], t: number): [string, number] | null {
  let lo = 0;
  let hi = points.length - 1;
  if (hi < 0) return null;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (toTime(points[mid][0]) < t) lo = mid + 1;
    else hi = mid;
  }
  const a = points[Math.max(0, lo - 1)];
  const b = points[lo];
  return Math.abs(toTime(a[0]) - t) < Math.abs(toTime(b[0]) - t) ? a : b;
}

export default function EquityChart({ series, log = true }: { series: Series[]; log?: boolean }) {
  const [hidden, setHidden] = useState<Set<string>>(new Set());
  const [hoverT, setHoverT] = useState<number | null>(null);
  const svgRef = useRef<SVGSVGElement>(null);
  const boxRef = useRef<HTMLDivElement>(null);
  // draw at the real pixel width so labels stay readable on a phone
  const [W, setW] = useState(800);
  useEffect(() => {
    const el = boxRef.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setW(Math.max(280, Math.round(e.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  const H = Math.round(Math.min(360, Math.max(230, W * 0.62)));
  const shown = series.filter((s) => !hidden.has(s.name) && s.points.length > 1);

  const geo = useMemo(() => {
    const all = shown.flatMap((s) => s.points);
    if (!all.length) return null;
    const t0 = Math.min(...all.map((p) => toTime(p[0])));
    const t1 = Math.max(...all.map((p) => toTime(p[0])));
    const vals = all.map((p) => p[1]).filter((v) => v > 0);
    const vmin = Math.min(...vals);
    const vmax = Math.max(...vals);
    const f = (v: number) => (log ? Math.log10(Math.max(v, 1e-9)) : v);
    const y0 = f(vmin);
    const y1 = f(vmax) === y0 ? y0 + 1 : f(vmax);
    const x = (t: number) => PAD.l + ((t - t0) / Math.max(1, t1 - t0)) * (W - PAD.l - PAD.r);
    const y = (v: number) => H - PAD.b - ((f(v) - y0) / (y1 - y0)) * (H - PAD.t - PAD.b);
    const yTicks = log ? logTicks(vmin, vmax) : [vmin, (vmin + vmax) / 2, vmax];
    const years: number[] = [];
    const ya = new Date(t0).getUTCFullYear();
    const yb = new Date(t1).getUTCFullYear();
    const step = Math.max(1, Math.ceil((yb - ya + 1) / Math.max(3, Math.floor(W / 90))));
    for (let yr = ya + 1; yr <= yb; yr += step) years.push(yr);
    return { t0, t1, x, y, yTicks, years };
  }, [shown, log, W, H]);

  function onMove(e: React.PointerEvent<SVGSVGElement>) {
    if (!geo || !svgRef.current) return;
    const r = svgRef.current.getBoundingClientRect();
    const px = ((e.clientX - r.left) / r.width) * W;
    const frac = Math.min(1, Math.max(0, (px - PAD.l) / (W - PAD.l - PAD.r)));
    setHoverT(geo.t0 + frac * (geo.t1 - geo.t0));
  }

  const tips =
    hoverT !== null ? shown.map((s) => ({ s, p: nearest(s.points, hoverT) })).filter((x) => x.p) : [];

  return (
    <div ref={boxRef}>
      <div className="chips" style={{ marginBottom: 8 }}>
        {series.map((s) => (
          <button
            key={s.name}
            type="button"
            className={`chip ${hidden.has(s.name) ? "off" : ""}`}
            onClick={() =>
              setHidden((h) => {
                const n = new Set(h);
                if (n.has(s.name)) n.delete(s.name);
                else n.add(s.name);
                return n;
              })
            }
          >
            <span className="dot" style={{ background: s.color }} />
            {s.label}
          </button>
        ))}
      </div>
      {geo ? (
        <svg
          ref={svgRef}
          className="chart"
          viewBox={`0 0 ${W} ${H}`}
          role="img"
          aria-label="Account value over time"
          onPointerMove={onMove}
          onPointerDown={onMove}
          onPointerLeave={() => setHoverT(null)}
        >
          {geo.yTicks.map((v) => (
            <g key={v}>
              <line className="grid-line" x1={PAD.l} x2={W - PAD.r} y1={geo.y(v)} y2={geo.y(v)} />
              <text x={PAD.l - 6} y={geo.y(v) + 4} textAnchor="end">
                {money(v)}
              </text>
            </g>
          ))}
          {geo.years.map((yr) => {
            const xx = geo.x(Date.UTC(yr, 0, 1));
            return (
              <text key={yr} x={xx} y={H - 8} textAnchor="middle">
                {yr}
              </text>
            );
          })}
          {shown.map((s) => (
            <path
              key={s.name}
              d={s.points.map((p, i) => `${i ? "L" : "M"}${geo.x(toTime(p[0])).toFixed(1)},${geo.y(p[1]).toFixed(1)}`).join("")}
              fill="none"
              stroke={s.color}
              strokeWidth={s.dashed ? 1.6 : 2}
              strokeDasharray={s.dashed ? "6 4" : undefined}
              strokeLinejoin="round"
            />
          ))}
          {hoverT !== null && (
            <line x1={geo.x(hoverT)} x2={geo.x(hoverT)} y1={PAD.t} y2={H - PAD.b} stroke="#8b949e" strokeDasharray="3 3" />
          )}
          {tips.map(({ s, p }) => (
            <circle key={s.name} cx={geo.x(toTime(p![0]))} cy={geo.y(p![1])} r={3.5} fill={s.color} />
          ))}
        </svg>
      ) : (
        <p className="muted">Nothing to draw.</p>
      )}
      <div className="chart-tip muted">
        {tips.length ? (
          <>
            {tips[0].p![0]}:{" "}
            {tips.map(({ s, p }) => (
              <span key={s.name} style={{ marginRight: 10, whiteSpace: "nowrap" }}>
                <span className="dot" style={{ background: s.color }} />
                {money(p![1])}
              </span>
            ))}
          </>
        ) : (
          "Touch or hover the chart to see values. Log scale, so equal heights mean equal percentage moves."
        )}
      </div>
    </div>
  );
}

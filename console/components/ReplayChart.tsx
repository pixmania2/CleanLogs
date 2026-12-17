"use client";

import { useEffect, useRef, useState } from "react";

import { type Incident, duration } from "@/lib/incidents";

const HEIGHT = 230;
const LEFT = 48;
const BOTTOM = 30;
const TOP = 44;

export function chartTitle({ chart }: Incident): string {
  if (chart.measure === "handled") return `Messages ${chart.service} handled, every 5 s`;
  if (chart.measure === "failed") return `Failed requests, ${chart.operation}`;
  return `Time taken by the slowest 5%, ${chart.operation}`;
}

/** The recorded measure as bars, lit up to the moment the replay has reached. */
export function ReplayChart({ incident, at, id }: { incident: Incident; at: number; id: string }) {
  const svg = useRef<SVGSVGElement>(null);
  const [width, setWidth] = useState(0);
  useEffect(() => {
    const element = svg.current!;
    const watch = new ResizeObserver(() => setWidth(element.clientWidth));
    watch.observe(element);
    return () => watch.disconnect();
  }, []);

  const { measure, seconds, values } = incident.chart;
  const shown = measure === "failed" ? values.map((v) => v * 100) : values;
  const max = measure === "failed" ? 100 : Math.max(1, ...shown) * 1.1;
  const unit = (n: number) => (measure === "handled" ? `${Math.round(n)}` : measure === "failed" ? `${Math.round(n)}%` : duration(n));
  const x = (t: number) => LEFT + ((t + 90) / 180) * (width - LEFT - 4);
  const y = (n: number) => HEIGHT - BOTTOM - (n / max) * (HEIGHT - BOTTOM - TOP);
  const bar = Math.max(1, (width - LEFT) / seconds.length - 2);
  const mark = (t: number, text: string, row: number, color: string, before = false) => (
    <g key={text}>
      <path d={`M${x(t)} ${row + 4}V${HEIGHT - BOTTOM}`} stroke={color} strokeWidth={2} />
      <text x={x(t) + (before ? -6 : 6)} y={row + 12} textAnchor={before ? "end" : "start"} style={{ fill: color }}>
        {text}
      </text>
    </g>
  );

  return (
    <svg ref={svg} role="img" aria-labelledby={id} viewBox={`0 0 ${width || 1} ${HEIGHT}`} style={{ height: HEIGHT }}>
      {width > 0 && (
        <>
          {[0, 0.5, 1].map((f) => (
            <g key={f}>
              <path d={`M${LEFT} ${y(max * f)}H${width}`} stroke="var(--line)" />
              <text x={LEFT - 6} y={y(max * f) + 4} textAnchor="end">
                {unit(max * f)}
              </text>
            </g>
          ))}
          {seconds.map((t, i) => (
            <rect
              key={t}
              x={x(t) + 1}
              y={y(shown[i])}
              width={bar}
              height={Math.max(0, HEIGHT - BOTTOM - y(shown[i]))}
              opacity={t <= at ? 1 : 0.22}
              fill={t >= incident.injected - 5 && (measure !== "failed" || values[i] > 0) ? "var(--red)" : "var(--bar)"}
            />
          ))}
          {[-60, 0, 60].map((t) => (
            <text key={t} x={x(t)} y={HEIGHT - 8} textAnchor="middle">
              {t > 0 ? "+" : ""}
              {t} s
            </text>
          ))}
          {mark(0, "Detected", 0, "var(--ink)")}
          {mark(60, "Investigated", 18, "var(--purple)", true)}
          {mark(incident.injected, "We broke it", 18, "var(--red)", true)}
          <path d={`M${x(at)} ${TOP}V${HEIGHT - BOTTOM}`} stroke="var(--ink)" strokeDasharray="3 3" />
        </>
      )}
    </svg>
  );
}

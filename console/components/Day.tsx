"use client";

import { useEffect, useRef } from "react";

import { Split } from "@/components/Split";
import soak from "@/data/soak.json";
import { prefersCalm } from "@/lib/motion";

type Incident = { hour: number; seconds: number; services: string[]; counted: boolean };

const INCIDENTS = soak.incidents as Incident[];
const P95 = soak.series.p95_ms;
const P50 = soak.series.p50_ms;
const COUNTED = INCIDENTS.filter((incident) => incident.counted);
const STATS: [number, string, string][] = [
  [soak.orders, "orders placed", ""],
  [soak.spans, "spans traced", ""],
  [soak.logs, "log lines", ""],
  [soak.events, "Kafka events read", ""],
  [soak.writes, "database writes", ""],
  [soak.unexpected, "unexpected errors", "zero"],
];

/** Millions as 11.6M, so the counters fit; anything smaller in full. */
const short = (n: number) => (n >= 1e6 ? `${(n / 1e6).toFixed(1)}M` : Math.round(n).toLocaleString("en-US"));

const W = 1000;
const H = 260;
const TOP = 20;
const BOTTOM = 34;
const MAX = 450;
const x = (i: number, n: number) => (i / (n - 1)) * W;
const y = (ms: number) => TOP + (1 - Math.min(ms, MAX) / MAX) * (H - TOP - BOTTOM);
const line = (values: number[]) => values.map((v, i) => `${i ? "L" : "M"}${x(i, values.length).toFixed(1)} ${y(v).toFixed(1)}`).join("");
const hourX = (hour: number) => (hour / soak.hours) * W;

const DIAL = 150;
const around = (hour: number, r: number) => {
  const a = (hour / soak.hours) * Math.PI * 2 - Math.PI / 2;
  // Rounded, because the server and the browser can differ in the last digits of cos and sin.
  return [DIAL + Math.cos(a) * r, DIAL + Math.sin(a) * r].map((v) => Math.round(v * 100) / 100);
};

/** The 24-hour run without faults: a dial that sweeps through the day, counters and the latency line. */
export function Day() {
  const section = useRef<HTMLElement>(null);

  useEffect(() => {
    const element = section.current!;
    const calm = prefersCalm();
    let frame = 0;
    const play = () => {
      element.classList.add("go");
      const start = performance.now();
      const step = (now: number) => {
        const t = calm ? 1 : Math.min(1, (now - start) / 2600);
        const k = 1 - Math.pow(1 - t, 3);
        element.querySelectorAll<HTMLElement>("[data-to]").forEach((count) => {
          count.textContent = short(Number(count.dataset.to) * k);
        });
        const clock = element.querySelector<HTMLElement>(".dial-time")!;
        const minutes = Math.round(k * soak.hours * 60);
        clock.textContent = `${String(Math.floor(minutes / 60)).padStart(2, "0")}:${String(minutes % 60).padStart(2, "0")}`;
        element.style.setProperty("--k", String(k));
        if (t < 1) frame = requestAnimationFrame(step);
      };
      frame = requestAnimationFrame(step);
    };
    const watch = new IntersectionObserver(
      ([entry]) => {
        if (!entry.isIntersecting) return;
        watch.disconnect();
        play();
      },
      { rootMargin: "-20% 0px" },
    );
    watch.observe(element);
    return () => {
      watch.disconnect();
      cancelAnimationFrame(frame);
    };
  }, []);

  const [ex, ey] = around(0, 128);
  return (
    <section className="day wide" id="day" data-world="replay" ref={section} aria-labelledby="day-title">
      <span className="kicker mono">The long run</span>
      <Split id="day-title" text="One full day without a fault" />
      <p className="lead soft">
        The platform ran for 24 hours at three orders a second while the detector watched. No faults, no restarts, no one
        touching it. This is what a quiet day looks like.
      </p>

      <div className="day-top">
        <figure className="dial glass" aria-label={`A 24-hour dial with ${COUNTED.length} false alarms marked`}>
          <svg viewBox="0 0 300 300" aria-hidden="true">
            <circle className="dial-track" cx={DIAL} cy={DIAL} r="128" />
            <circle className="dial-sweep" cx={DIAL} cy={DIAL} r="128" pathLength="1" />
            {Array.from({ length: 24 }, (_, h) => {
              const [x1, y1] = around(h, 112);
              const [x2, y2] = around(h, h % 6 ? 118 : 106);
              return <line key={h} x1={x1} y1={y1} x2={x2} y2={y2} className="dial-tick" />;
            })}
            {INCIDENTS.map((incident) => {
              const [cx, cy] = around(incident.hour, 128);
              return (
                <circle
                  key={incident.hour}
                  cx={cx}
                  cy={cy}
                  r={incident.counted ? 8 : 5}
                  className={`dial-mark ${incident.counted ? "counted" : "busy"}`}
                  style={{ transitionDelay: `${(incident.hour / soak.hours) * 2.6}s` }}
                />
              );
            })}
            <circle cx={ex} cy={ey} r="4" className="dial-start" />
          </svg>
          <div className="dial-face">
            <span className="dial-time mono">00:00</span>
            <span className="mono">hours running</span>
          </div>
          <figcaption className="mono">
            <span>
              <i className="counted" /> false alarm
            </span>
            <span>
              <i className="busy" /> laptop busy with other work
            </span>
          </figcaption>
        </figure>

        <ul className="counters">
          {STATS.map(([n, label, tone]) => (
            <li key={label} className={`glass ${tone}`}>
              <b className="mono" data-to={n} aria-label={n.toLocaleString("en-US")}>
                {short(n)}
              </b>
              <span>{label}</span>
            </li>
          ))}
        </ul>
      </div>

      <figure className="latency glass">
        <figcaption>
          <b>How long an order took, every ten minutes</b>
          <span className="mono">
            <i className="p95" /> slowest 5% <i className="p50" /> typical
          </span>
        </figcaption>
        <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img" aria-label="Order latency across the day, flat apart from a few short bumps">
          {[0, 150, 300, 450].map((ms) => (
            <g key={ms}>
              <line x1="0" x2={W} y1={y(ms)} y2={y(ms)} className="grid" />
            </g>
          ))}
          {INCIDENTS.map((incident) => (
            <rect
              key={incident.hour}
              x={hourX(incident.hour) - 3}
              width="6"
              y={TOP}
              height={H - TOP - BOTTOM}
              className={`band ${incident.counted ? "counted" : "busy"}`}
            />
          ))}
          <path d={`${line(P95)}L${W} ${H - BOTTOM}L0 ${H - BOTTOM}Z`} className="area" />
          <path d={line(P95)} className="trace p95" pathLength="1" />
          <path d={line(P50)} className="trace p50" pathLength="1" />
        </svg>
        <div className="axis mono" aria-hidden="true">
          {[0, 6, 12, 18, 24].map((h) => (
            <span key={h} style={{ left: `${(h / 24) * 100}%` }}>
              {h}h
            </span>
          ))}
          <span className="ms" style={{ top: `${(y(450) / H) * 100}%` }}>
            450 ms
          </span>
          <span className="ms" style={{ top: `${(y(150) / H) * 100}%` }}>
            150 ms
          </span>
        </div>
      </figure>

      <div className="day-notes">
        <p>
          <b>{soak.declined.toLocaleString("en-US")} orders were declined on purpose</b>, one in every 25, to keep the
          payment path honest. Everything else went through.
        </p>
        <p>
          <b>
            {COUNTED.length} false alarms, against a target of one.
          </b>{" "}
          Each was a short burst of slow payments at night that cleared within a minute. Four more incidents began while the
          same laptop was busy building software, which really did slow the platform, so they are shown but not counted.
        </p>
      </div>
    </section>
  );
}

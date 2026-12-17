"use client";

import { type CSSProperties, useEffect, useRef } from "react";

import { Split } from "@/components/Split";
import { FAULTS, INCIDENTS, isRight } from "@/lib/incidents";

// From the lab's scorecard of the same recordings (docs/scorecard.md).
const RACES: [string, [string, number, number][]][] = [
  ["Faults detected", [["Fixed threshold", 7, 12], ["2025 prototype", 11, 12], ["CleanLogs", 12, 12]]],
  ["Alerts that were right", [["Fixed threshold", 15, 15], ["2025 prototype", 54, 111], ["CleanLogs", 35, 36]]],
  ["Correct cause ranked first by Claude", [["Held-back faults", 3, 4], ["Tuning faults", 8, 8]]],
];
// Each bar starts a little after the one before it.
const DELAYS = RACES.flatMap(([, lanes]) => lanes.map(([who]) => who)).map((_, i) => `${(0.12 * (i + 1)).toFixed(2)}s`);
const delayOf = (race: number, lane: number) => DELAYS[RACES.slice(0, race).reduce((n, [, lanes]) => n + lanes.length, 0) + lane];
const CIRCLE = 339.3; // 2π × 54, the ring's radius.
const RINGS: [number, number, string, string][] = [
  [12, 12, "faults detected", "#8b3dff"],
  [35, 36, "alerts were right", "#ff4fd8"],
  [INCIDENTS.filter(isRight).length, 12, "causes found first time", "#ffb21e"],
];
const ROWS = [...INCIDENTS].sort((a, b) => Number(b.held_back) - Number(a.held_back));

/** Rings and bars fill and numbers count up each time the scorecard comes into view. */
export function Scorecard() {
  const board = useRef<HTMLElement>(null);
  useEffect(() => {
    const element = board.current!;
    const calm = matchMedia("(prefers-reduced-motion:reduce)").matches;
    let frame = 0;
    let shown: boolean | null = null;
    const fill = (on: boolean) => {
      element.classList.toggle("go", on);
      cancelAnimationFrame(frame);
      const start = performance.now();
      const step = (now: number) => {
        const t = calm ? 1 : Math.min(1, (now - start) / 1600);
        const k = on ? 1 - Math.pow(1 - t, 3) : 0;
        element.querySelectorAll<HTMLElement>(".count").forEach((count) => {
          count.textContent = String(Math.round(Number(count.dataset.to) * k));
        });
        element.querySelectorAll<SVGCircleElement>(".arc").forEach((arc) => {
          arc.style.strokeDashoffset = String(CIRCLE * (1 - Number(arc.dataset.share) * k));
        });
        if (on && t < 1) frame = requestAnimationFrame(step);
      };
      step(start);
    };
    const watch = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting !== shown) fill((shown = entry.isIntersecting));
      },
      { rootMargin: "-15% 0px" },
    );
    watch.observe(element);
    return () => {
      watch.disconnect();
      cancelAnimationFrame(frame);
    };
  }, []);

  return (
    <section id="scorecard" ref={board} data-world="scorecard">
      <div className="wide">
        <span className="kicker mono">Results</span>
        <Split text="How it scores" />
        <p className="soft lead">
          Detection was scored on the same recordings against a simple fixed threshold and the 2025 prototype of this
          project.
        </p>
        <div className="rings">
          {RINGS.map(([n, all, text, color]) => (
            <div className="ring glass" key={text} style={{ "--c": color } as CSSProperties}>
              <svg viewBox="0 0 132 132" aria-hidden="true">
                <circle className="track" cx="66" cy="66" r="54" />
                <circle
                  className="arc"
                  cx="66"
                  cy="66"
                  r="54"
                  stroke={color}
                  strokeDasharray={CIRCLE}
                  strokeDashoffset={CIRCLE}
                  data-share={n / all}
                />
              </svg>
              <strong>
                <span className="count" data-to={n}>
                  0
                </span>{" "}
                of {all}
              </strong>
              <span>{text}</span>
            </div>
          ))}
        </div>
        <div className="race">
          {RACES.map(([name, lanes], race) => (
            <div key={name}>
              <h3>{name}</h3>
              {lanes.map(([who, n, all], lane) => (
                <div className={`lane ${/^(CleanLogs|Held)/.test(who) ? "us" : ""}`} key={who}>
                  <span>{who}</span>
                  <i style={{ width: `${(n / all) * 100}%`, "--d": delayOf(race, lane) } as CSSProperties} />
                  <b>
                    <span className="count" data-to={n}>
                      0
                    </span>{" "}
                    of {all}
                  </b>
                </div>
              ))}
            </div>
          ))}
        </div>
        <h3>Every answer, right or wrong</h3>
        <table className="stack">
          <thead>
            <tr>
              <th>What we broke</th>
              <th>True cause</th>
              <th>Claude&apos;s first answer</th>
              <th>Result</th>
            </tr>
          </thead>
          <tbody>
            {ROWS.map((incident, i) => {
              const [first] = incident.answer.causes;
              return (
                <tr key={incident.name} style={{ "--d": `${(i * 0.06).toFixed(2)}s` } as CSSProperties}>
                  <td data-l="Fault">
                    {FAULTS[incident.name]}
                    {incident.held_back && <strong> (held back)</strong>}
                  </td>
                  <td data-l="True cause">{incident.true_cause.join(", ")}</td>
                  <td data-l="Claude">
                    {first.component}, {first.type}
                  </td>
                  <td data-l="Result">{isRight(incident) ? <span className="yes">Right</span> : <span className="no">Wrong</span>}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}

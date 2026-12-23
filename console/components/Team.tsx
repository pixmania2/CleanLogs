"use client";

import { type CSSProperties, useEffect, useRef, useState } from "react";

import { Split } from "@/components/Split";

type Stop = { text: string; kind?: "end" | "miss" };
type Case = { name: string; hint: string; stops: (Stop | null)[]; result: string };

/** Who does what, in order. The last four are not finished yet. */
const STATIONS: [string, string, "code" | "claude" | "you"][] = [
  ["Detector", "notices", "code"],
  ["Triage", "real, or already over?", "claude"],
  ["Investigator", "finds the cause", "claude"],
  ["Challenger", "tries to prove it wrong", "claude"],
  ["Fix planner", "proposes one fix", "claude"],
  ["You", "approve or reject", "you"],
  ["Executor", "makes that change", "code"],
  ["Recovery", "undoes it if it fails", "code"],
];
const BUILT = 4;
const KINDS = { claude: "Claude, read-only", you: "A person decides", code: "Plain code" };

// What happened in the lab's runs. An empty stop was not part of that test.
const CASES: Case[] = [
  {
    name: "A passing blip",
    hint: "Live run",
    stops: [{ text: "Opens an incident" }, { text: "Already healed. Closed after 90 s", kind: "end" }],
    result: "Nobody was woken up, and no investigation was spent on it.",
  },
  {
    name: "Payment provider down",
    hint: "Live run",
    stops: [{ text: "Opens an incident" }, { text: "A real fault" }, { text: "Right cause, 2 minutes after detection", kind: "end" }],
    result: "From the first alert to the right cause in two minutes, without anyone asking.",
  },
  {
    name: "Orders that vanish quietly",
    hint: "Harder fault",
    stops: [{ text: "Opens an incident, then the alerts clear" }, { text: "Still losing 42% of orders. A real fault", kind: "end" }],
    result: "The alerts were gone, but the harm was not. Triage saw that in all three runs.",
  },
  {
    name: "Two faults at once",
    hint: "Sealed fault",
    stops: [
      { text: "Notices after 18 s" },
      null,
      { text: "A wrong cause first, in all 3 runs", kind: "miss" },
      { text: "Corrects all 3 answers", kind: "end" },
    ],
    result: "A second Claude with fresh eyes caught what the first one got wrong.",
  },
];

/** The response team: pick a case and follow it from station to station. */
export function Team() {
  const section = useRef<HTMLElement>(null);
  const [seen, setSeen] = useState(false);
  const [chosen, setChosen] = useState(0);
  const { stops, result } = CASES[chosen];
  const last = stops.length - 1;

  useEffect(() => {
    const watch = new IntersectionObserver(([entry]) => entry.isIntersecting && setSeen(true), { rootMargin: "-30% 0px" });
    watch.observe(section.current!);
    return () => watch.disconnect();
  }, []);

  return (
    <section className="wide team" id="team" data-world="replay" ref={section} aria-labelledby="team-title">
      <span className="kicker mono">Milestone two</span>
      <Split id="team-title" text="One answer is not a response" />
      <p className="lead">
        The first version named a cause and stopped. It never started by itself, nobody questioned it, and it blamed
        something even when the trouble was over. So the investigator got a team.
      </p>
      <div className="team-cases" role="group" aria-label="Pick a case">
        {CASES.map(({ name, hint }, i) => (
          <button type="button" key={name} className="card release" aria-pressed={i === chosen} onClick={() => setChosen(i)}>
            <small>{hint}</small>
            <b>{name}</b>
          </button>
        ))}
      </div>
      <div className={`team-stage glass ${seen ? "run-case" : ""}`} key={chosen} style={{ "--last": last } as CSSProperties}>
        <span className="team-track" aria-hidden="true">
          <i />
        </span>
        <ol>
          {STATIONS.map(([name, job, kind], i) => {
            const stop = stops[i];
            const state = i >= BUILT ? "soon" : stop ? `on ${stop.kind ?? ""}` : "off";
            return (
              <li key={name} className={`${kind} ${state}`} style={{ "--i": i } as CSSProperties}>
                <span className="team-node mono" aria-hidden="true">
                  {i + 1}
                </span>
                <div>
                  <b>{name}</b>
                  <small>{job}</small>
                  {i >= BUILT ? (
                    <span className="team-note mono">Being built</span>
                  ) : (
                    <span className="team-note">{stop?.text ?? (i < last ? "Not part of this test" : "")}</span>
                  )}
                </div>
              </li>
            );
          })}
        </ol>
      </div>
      <p className="team-result" aria-live="polite">
        {result}
      </p>
      <p className="team-key">
        {Object.entries(KINDS).map(([kind, text]) => (
          <span key={kind}>
            <i className={kind} /> {text}
          </span>
        ))}
      </p>
    </section>
  );
}

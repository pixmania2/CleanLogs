import type { CSSProperties } from "react";

import { Split } from "@/components/Split";

type Design = { name: string; how: string; agents: number[]; right: number; confident: number; tokens: number };

// Six sealed faults, three rounds each. The rule for winning was written down before they were opened.
const RUNS = 18;
const DESIGNS: Design[] = [
  { name: "Single", how: "One investigator, as in version one", agents: [1], right: 12, confident: 0, tokens: 58 },
  { name: "With a challenger", how: "A second Claude tries to prove the answer wrong", agents: [1, 1], right: 15, confident: 0, tokens: 160 },
  { name: "Swarm", how: "Specialists for logs, traces and metrics, then a lead", agents: [3, 1], right: 14, confident: 1, tokens: 186 },
  { name: "Vote of four", how: "Four investigators who never talk, then a vote", agents: [4], right: 12, confident: 3, tokens: 228 },
];
const WINNER = 1;
const MOST_TOKENS = Math.max(...DESIGNS.map(({ tokens }) => tokens));
// Rounds out of three with a true cause ranked first, in the order of the designs.
const FAULTS: [string, number[]][] = [
  ["Queue stopped", [3, 3, 3, 3]],
  ["Read-only database", [3, 3, 3, 3]],
  ["Blocking restaurant release", [3, 3, 3, 3]],
  ["Starved orders + broken delivery release", [3, 3, 3, 3]],
  ["Slow payment network + starved delivery", [0, 3, 2, 0]],
  ["Expired database login", [0, 0, 0, 0]],
];
const DECIDER = 4;

/** Is Claude needed to dismiss a blip? The same incidents, judged by a rule without AI. */
export function Rule() {
  return (
    <section className="wide rule" id="rule" data-world="story" aria-labelledby="rule-title">
      <span className="kicker mono">Does it need AI?</span>
      <Split id="rule-title" text="First, beat a one-line rule" />
      <p className="lead">
        Triage recognised all 12 blip runs and dismissed none of the 36 real faults. Then a rule with no AI did exactly
        the same: close it once every alert has cleared. So the lab built two faults that go quiet while customers are
        still losing their orders.
      </p>
      <div className="rule-row">
        <div className="glass" data-reveal>
          <span className="mono">The one-line rule</span>
          <b className="no">0 of 6</b>
          <span>Closed every one, with 42% to 100% of recent orders still being lost.</span>
        </div>
        <div className="glass gold" data-reveal>
          <span className="mono">Triage by Claude</span>
          <b>6 of 6</b>
          <span>Called each one a real fault, in all three runs of both.</span>
        </div>
      </div>
      <p className="soft">Two faults, three runs each, built to be hard for the rule. A good sign, not proof.</p>
    </section>
  );
}

/** Four ways to arrange the agents, and how each did on faults that none of them had seen. */
export function Exam() {
  return (
    <section className="wide exam" id="exam" data-world="scorecard" aria-labelledby="exam-title">
      <span className="kicker mono">The sealed exam</span>
      <Split id="exam-title" text="Do more agents find more causes?" />
      <p className="lead">
        Six new faults stayed sealed until all four designs were frozen and the rule for winning was written down. Then
        they were opened once.
      </p>
      <ol className="designs">
        {DESIGNS.map(({ name, how, agents, right, confident, tokens }, i) => (
          <li key={name} className={`glass ${i === WINNER ? "gold" : ""}`} data-reveal>
            {i === WINNER && <span className="crown mono">Winner</span>}
            <span className="agents" aria-hidden="true">
              {agents.map((count, column) => (
                <span key={column}>
                  {Array.from({ length: count }, (_, n) => (
                    <i key={n} style={{ "--d": `${column * 0.5 + n * 0.12}s` } as CSSProperties} />
                  ))}
                </span>
              ))}
            </span>
            <h3>{name}</h3>
            <p>{how}</p>
            <strong>
              {right}
              <small> of {RUNS} right first</small>
            </strong>
            <span className="tokens" aria-hidden="true">
              <i style={{ width: `${(tokens / MOST_TOKENS) * 100}%` }} />
            </span>
            <small className="mono">
              {tokens},000 tokens an incident
              <br />
              {confident || "No"} confident wrong {confident === 1 ? "answer" : "answers"}
            </small>
          </li>
        ))}
      </ol>
      <h3>Fault by fault</h3>
      <div className="grid-scroll" tabIndex={0} role="region" aria-label="Results for each sealed fault">
        <table className="rounds" data-reveal>
          <thead>
            <tr>
              <th>Sealed fault</th>
              {DESIGNS.map(({ name }) => (
                <th key={name}>{name}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {FAULTS.map(([fault, rounds], row) => (
              <tr key={fault} className={row === DECIDER ? "decider" : ""}>
                <td>{fault}</td>
                {rounds.map((right, i) => (
                  <td key={DESIGNS[i].name}>
                    <span className="sr">{right} of 3</span>
                    <span className="dots" aria-hidden="true">
                      {[0, 1, 2].map((n) => (
                        <i key={n} className={n < right ? "lit" : ""} style={{ "--d": `${row * 0.08 + i * 0.05 + n * 0.04}s` } as CSSProperties} />
                      ))}
                    </span>
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="day-notes">
        <p>
          <b>One fault decided it.</b> Four were right every time, whatever the design. The whole lead comes from the
          highlighted row, so the win is real but thin.
        </p>
        <p>
          <b>Voting repeats mistakes.</b> All four investigators agreed on the first cause every time, right or wrong.
        </p>
        <p>
          <b>More agents cannot fix a blind spot.</b> The logs named the expired login hundreds of times, in a field that
          the log tool never showed. With that repaired, a re-run found it 3 times out of 3.
        </p>
      </div>
    </section>
  );
}

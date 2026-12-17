"use client";

import { useEffect, useRef, useState } from "react";

import { Deck } from "@/components/Deck";
import { Gallery } from "@/components/Gallery";
import { ReplayChart, chartTitle } from "@/components/ReplayChart";
import { Split } from "@/components/Split";
import { type Alert, FAULTS, type Incident, byName, harmSentence, isRight, symptom } from "@/lib/incidents";
import { PLACES, type View, createScene } from "@/lib/scene";

const START = -30; // The replay starts this many seconds before the incident opened.
const END = 85;
const INVESTIGATED = 60; // Claude was asked this long after the incident opened.
const NAMED = 74; // When the replay shows the cause that Claude named.
const READING = ["payment-service", "payment-provider", "order-service", "postgres", "kafka", "restaurant-service"];
const STORY_SAYS = [
  "A model of the real platform",
  "Order, price, pay, save, queue, deliver, notify",
  "",
  "Red labels: services that raised alerts",
  "Claude reads telemetry, one service at a time",
  "Red bolt: what we broke. Gold ring: what Claude named",
];

function AlertList({ alerts }: { alerts: Alert[] }) {
  // Keyed by alert, so a line fades in once, when its alert arrives.
  return alerts.map((alert, i) => (
    <li key={`${i}-${alert[0]}-${alert[1]}`}>
      <b>{alert[1]}</b> {symptom(alert)}
    </li>
  ));
}

export function Console() {
  const [chosen, setChosen] = useState<Incident>(() => byName("payment-provider-down"));
  const [at, setAt] = useState(START);
  const [playing, setPlaying] = useState(true);
  const [revealed, setRevealed] = useState(false);
  const [line, setLine] = useState<{ id: string; text: string; service: string | null } | null>(null);
  const home = useRef<HTMLDivElement>(null);
  const slot = useRef<HTMLDivElement>(null);
  const steps = useRef<HTMLDivElement>(null);
  // The animation reads these every frame, without waiting for React.
  const live = useRef({ chosen, at, playing, revealed, focus: null as string | null, storyT: 0, step: -1 });

  const choose = (incident: Incident) => {
    setChosen(incident);
    setRevealed(false);
    setLine(null);
    setAt(START);
    setPlaying(true);
    Object.assign(live.current, { chosen: incident, at: START, playing: true, revealed: false, focus: null, storyT: incident.injected - 4 });
  };
  const togglePlay = () => {
    const replayAgain = !live.current.playing && live.current.at >= END;
    if (replayAgain) live.current.at = START;
    live.current.playing = !live.current.playing;
    setPlaying(live.current.playing);
    setAt(live.current.at);
  };
  const seek = (value: number) => {
    Object.assign(live.current, { at: value, playing: false });
    setAt(value);
    setPlaying(false);
  };

  useEffect(() => {
    const calm = matchMedia("(prefers-reduced-motion:reduce)").matches;
    const state = live.current;
    if (calm) Object.assign(state, { at: END, playing: false });
    const stage = document.createElement("div");
    stage.className = "stage";
    const canvas = document.createElement("canvas");
    canvas.setAttribute("role", "img");
    canvas.setAttribute("aria-label", "An animated 3D model of the food delivery platform");
    const tags = document.createElement("div");
    tags.className = "tags";
    tags.setAttribute("aria-hidden", "true");
    const say = document.createElement("div");
    say.className = "say";
    stage.append(canvas, tags, say);
    home.current!.append(stage);
    const tell = (text: string) => {
      if (say.textContent !== text) say.replaceChildren(Object.assign(document.createElement("span"), { textContent: text }));
    };

    const view: View = { incident: null, t: -60, showFault: false, replay: false, step: 0, alerts: new Set(), reading: null, named: null };
    let scene: ReturnType<typeof createScene> | null = null;
    try {
      scene = createScene(stage, canvas, tags, view, calm);
    } catch (error) {
      console.error(error);
      tell("The 3D model needs WebGL, which is not available here. Everything else on this page still works.");
    }

    let before = 0;
    let shownAt = START;
    let shownPlaying = true;
    let request = 0;
    const tick = (now: number) => {
      request = requestAnimationFrame(tick);
      const dt = Math.min(0.1, (now - before) / 1000);
      before = now;
      // React redraws the chart and the clock a few times a second, not every frame.
      if (Math.abs(state.at - shownAt) >= 0.5 || (!state.playing && state.at !== shownAt)) {
        shownAt = state.at;
        setAt(state.at);
      }
      if (state.playing !== shownPlaying) {
        shownPlaying = state.playing;
        setPlaying(state.playing);
      }
      const box = slot.current!.getBoundingClientRect();
      const inReplay = box.top < innerHeight * 0.75 && box.bottom > 0;
      if (!inReplay && home.current!.getBoundingClientRect().bottom <= 0) return;
      const place = inReplay ? slot.current! : home.current!;
      if (stage.parentNode !== place) place.append(stage);

      let text: string;
      if (inReplay) {
        if (state.playing) {
          state.at = Math.min(END, state.at + dt * 5);
          if (state.at >= END) state.playing = false;
        }
        const incident = state.chosen;
        const reading = state.at >= INVESTIGATED && state.at < NAMED ? READING[Math.floor(now / 700) % READING.length] : null;
        Object.assign(view, {
          replay: true,
          incident,
          t: state.at,
          showFault: state.revealed,
          alerts: new Set(incident.alerts.filter((a) => a[0] <= state.at).map((a) => a[1])),
          reading,
          named: state.focus ?? (state.at >= NAMED ? incident.answer.causes[0].component : null),
        });
        text =
          state.at < 0
            ? "Orders are flowing"
            : state.at < INVESTIGATED
              ? "The detector has opened an incident"
              : state.at < NAMED
                ? "Claude is reading the telemetry"
                : "Claude has named a cause";
      } else {
        let step = 0;
        steps.current!.querySelectorAll(".step").forEach((element, i) => {
          if (element.getBoundingClientRect().top < innerHeight * 0.6) step = i;
        });
        const incident = state.chosen;
        if (step !== state.step) {
          state.step = step;
          state.storyT = step === 2 ? incident.injected - 4 : 10;
        }
        state.storyT += dt * 4;
        if (state.storyT > END) state.storyT = step === 2 ? incident.injected - 4 : 10;
        Object.assign(view, {
          replay: false,
          step,
          incident: step >= 2 ? incident : null,
          t: state.storyT,
          showFault: step === 2 || step === 5,
          alerts: new Set(step >= 3 ? incident.alerts.map((a) => a[1]) : []),
          reading: step === 4 ? READING[Math.floor(now / 900) % READING.length] : null,
          named: step === 5 ? incident.answer.causes[0].component : null,
        });
        text =
          step === 2
            ? state.storyT < incident.injected
              ? "Working normally"
              : `Broken: ${FAULTS[incident.name]}`
            : STORY_SAYS[step];
      }
      if (scene) {
        tell(text);
        scene.frame(dt);
      }
    };
    request = requestAnimationFrame(tick);
    return () => {
      cancelAnimationFrame(request);
      scene?.dispose();
      stage.remove();
    };
  }, []);

  const [first] = chosen.answer.causes;
  const raised = chosen.alerts.filter((a) => a[0] <= at);
  return (
    <>
      <section id="story" data-world="story">
        <div className="stick" ref={home} />
        <div className="steps" ref={steps}>
          <div className="timeline" data-draw aria-hidden="true" />
          <div className="step" data-reveal>
            <span className="num mono" aria-hidden="true">00</span>
            <div className="panel glass">
              <span className="kicker mono">What this is</span>
              <Split text="We break a food delivery platform, then ask an AI what went wrong" />
              <p>
                CleanLogs is a test for AI investigators. We cause every failure ourselves, so we know the right answer and
                can check how often the AI finds it.
              </p>
              <p className="soft">Scroll to follow an order.</p>
            </div>
          </div>
          <div className="step" data-reveal>
            <span className="num mono" aria-hidden="true">01</span>
            <div className="panel glass">
              <span className="kicker mono">Step 1</span>
              <Split text="First, a platform that works" />
              <p>
                Simulated customers place about three orders a second. The restaurant prices each order, the customer
                pays, and both are saved in Postgres. Then the Kafka queue passes the order to the kitchen, the courier and
                the notification service, which tells the customer.
              </p>
              <p>It is real software running in containers: five services in Java and Python. Every step leaves logs, metrics and traces.</p>
              <div className="key">
                <span>
                  <i style={{ background: "#e0a96a" }} />
                  An order
                </span>
                <span>
                  <i className="spark save" />
                  Saved in Postgres
                </span>
                <span>
                  <i className="spark event" />
                  Event read from the queue
                </span>
                <span>
                  <i className="spark ping" />
                  Message to the customer
                </span>
              </div>
            </div>
          </div>
          <div className="step" data-reveal>
            <span className="num mono" aria-hidden="true">02</span>
            <div className="panel glass">
              <span className="kicker mono">Step 2</span>
              <Split text="Then we break one thing" />
              <p>The fault lab can cause 12 different failures, always from outside the running services. Choose one and watch the model.</p>
              <Deck selected={chosen} onPick={choose} />
              <p>
                <strong>{chosen.description}</strong> In the recording, {harmSentence(chosen)}.
              </p>
            </div>
          </div>
          <div className="step" data-reveal>
            <span className="num mono" aria-hidden="true">03</span>
            <div className="panel glass">
              <span className="kicker mono">Step 3</span>
              <Split text="A detector notices" />
              <p>
                It has learned what normal looks like, and raises an alert when a service fails or slows down. Related
                alerts become one incident. It does not know that we broke anything.
              </p>
              <ul className="feed">
                <li className="soft">
                  {FAULTS[chosen.name]}: noticed after {-chosen.injected} seconds
                </li>
                <AlertList alerts={chosen.alerts} />
              </ul>
            </div>
          </div>
          <div className="step" data-reveal>
            <span className="num mono" aria-hidden="true">04</span>
            <div className="panel glass">
              <span className="kicker mono">Step 4</span>
              <Split text="Claude investigates" />
              <p>
                Claude gets only those alerts and eight tools that read telemetry. It is not told about the fault, and it
                cannot change the system or open a file.
              </p>
              <p>Every claim must point to a line of evidence. Claims that cite missing lines or wrong numbers are sent back.</p>
              <p className="soft">
                For this fault, Claude looked for {chosen.seconds} seconds and used its tools {chosen.tool_calls} times.
              </p>
            </div>
          </div>
          <div className="step" data-reveal>
            <span className="num mono" aria-hidden="true">05</span>
            <div className="panel glass">
              <span className="kicker mono">Step 5</span>
              <Split text="We compare the answer with the truth" />
              <p>
                <strong>What we did:</strong> {chosen.description}
                <br />
                <strong>What Claude said:</strong> {first.component}, {first.type}.{" "}
                {isRight(chosen) ? "That is right." : <span className="no">That is wrong.</span>}
              </p>
              <p>We improved the investigator on eight of the faults. The other four were held back as a fair test, and it found 3 of those 4.</p>
              <p>
                <a className="btn solid magnet" href="#replay" onClick={() => choose(chosen)}>
                  Replay this incident
                </a>
              </p>
            </div>
          </div>
        </div>
      </section>

      <Gallery onPick={choose} />

      <section id="replay" className="wide" data-world="replay">
        <span className="kicker mono">Recorded incidents</span>
        <Split text="Replay a real incident" />
        <p className="soft lead">
          These are the same 12 faults, recorded from the running platform. Pick one, watch it unfold, read Claude&apos;s
          answer, then check whether it was right.
        </p>
        <Deck selected={chosen} onPick={choose} />
        <div className="play">
          <div className="slot" ref={slot} />
          <div>
            <h3 id="chart-title">{chartTitle(chosen)}</h3>
            <ReplayChart incident={chosen} at={at} id="chart-title" />
            <ul className="feed">
              {raised.length ? <AlertList alerts={raised.slice(-3)} /> : <li className="soft">No alerts yet</li>}
            </ul>
          </div>
        </div>
        <div className="bar">
          <button type="button" className="btn solid" onClick={togglePlay}>
            {playing ? "Pause" : at >= END ? "Replay" : "Play"}
          </button>
          <input
            type="range"
            min={-60}
            max={END}
            step={0.5}
            value={at}
            aria-label="Time from detection, in seconds"
            onChange={(event) => seek(Number(event.target.value))}
          />
          <output>
            {at > 0 ? "+" : ""}
            {Math.round(at)} s
          </output>
        </div>
        <div className="answer">
          <div>
            <p className="soft">
              Claude looked for {chosen.seconds} seconds and used its tools {chosen.tool_calls} times
            </p>
            {chosen.answer.causes.map((cause, n) => (
              <div className="cause" key={`${cause.component}-${cause.type}`}>
                <h3>
                  {n ? "Less likely: " : ""}
                  {cause.component}, {cause.type}
                </h3>
                <p>{cause.explanation}</p>
                {cause.claims.map((claim) => (
                  <div className="claim" key={claim.statement}>
                    {claim.statement}{" "}
                    <span className="refs">
                      {claim.evidence.map((id) => (
                        <button
                          type="button"
                          key={id}
                          aria-pressed={line?.id === id}
                          onClick={() => {
                            const text = chosen.evidence[id];
                            const service = Object.keys(PLACES).find((name) => (text ?? claim.statement).includes(name)) ?? null;
                            live.current.focus = service;
                            setLine({ id, text: text ?? "", service });
                          }}
                        >
                          {id}
                        </button>
                      ))}
                    </span>
                  </div>
                ))}
              </div>
            ))}
          </div>
          <div className="side">
            <div className={`box ${revealed ? `open ${isRight(chosen) ? "right" : "wrong"}` : ""}`}>
              {revealed ? (
                <>
                  <h3>{isRight(chosen) ? "Claude was right" : "Claude was wrong"}</h3>
                  <p>
                    {chosen.description} In the recording, {harmSentence(chosen)}.
                  </p>
                  <p>
                    <strong>True cause:</strong> {chosen.true_cause.join(", ")}
                  </p>
                  <p>
                    {chosen.held_back
                      ? "Held back: the investigator was never improved on this fault."
                      : "The investigator was improved using this fault."}
                  </p>
                </>
              ) : (
                <>
                  <p>
                    <strong>We broke:</strong> {FAULTS[chosen.name]}. Read Claude&apos;s answer on the left. Did it find the cause?
                  </p>
                  <button
                    type="button"
                    className="btn solid"
                    onClick={() => {
                      live.current.revealed = true;
                      setRevealed(true);
                    }}
                  >
                    Check Claude&apos;s answer
                  </button>
                </>
              )}
            </div>
            <div className="box">
              <h3>{line ? `Evidence ${line.id}` : "Evidence"}</h3>
              <p>
                {!line
                  ? "Choose a number beside a claim to see the line of telemetry behind it."
                  : line.text || "The text of this line was not saved in these first runs. Runs from now on keep it."}
              </p>
            </div>
            <div className="box">
              <h3>Next step</h3>
              <p>{chosen.answer.next_step}</p>
            </div>
          </div>
        </div>
      </section>
    </>
  );
}

import type { Metadata } from "next";
import Link from "next/link";
import type { CSSProperties, ReactNode } from "react";

import { Experience } from "@/components/Experience";
import { Flow } from "@/components/Flow";
import { Header } from "@/components/Header";
import { Split } from "@/components/Split";

export const metadata: Metadata = {
  title: "CleanLogs case study",
  description:
    "How CleanLogs tests an AI incident investigator: break a real platform on purpose, then check every answer against the known cause.",
};

function Chapter({ n, label, title, world, children }: { n: string; label: string; title: string; world: string; children: ReactNode }) {
  return (
    <section className="chapter" data-world={world} aria-labelledby={`c${n}`}>
      <div className="chapter-side">
        <span className="num mono" aria-hidden="true">
          {n}
        </span>
        <span className="kicker mono">{label}</span>
      </div>
      <div className="chapter-body">
        <Split id={`c${n}`} text={title} />
        {children}
      </div>
    </section>
  );
}

type Bar = [who: string, n: number, all: number, us?: boolean];

function Bars({ title, bars }: { title: string; bars: Bar[] }) {
  return (
    <div className="bars" data-reveal>
      <h3>{title}</h3>
      {bars.map(([who, n, all, us], i) => (
        <div className={`lane ${us ? "us" : ""}`} key={who}>
          <span>{who}</span>
          <i style={{ width: `${(n / all) * 100}%`, "--d": `${0.15 * i}s` } as CSSProperties} />
          <b>
            {n} of {all}
          </b>
        </div>
      ))}
    </div>
  );
}

function Lesson({ problem, found, fix }: { problem: string; found: string; fix: string }) {
  return (
    <li className="lesson glass" data-reveal>
      <b>{problem}</b>
      <span>{found}</span>
      <span className="fix">
        <span className="mono">Fix</span> {fix}
      </span>
    </li>
  );
}

export default function CaseStudy() {
  return (
    <>
      <Experience />
      <Header home={false} />
      <main id="content" className="study">
        <section className="study-hero" data-world="hero">
          <p className="kicker mono">Case study · rebuilt December 2026</p>
          <h1 className="display">
            Can an AI find <em>why</em> it broke?
          </h1>
          <p className="study-lede">
            Real incidents rarely come with an answer key, so nobody can say how often an AI investigator is right. CleanLogs
            makes its own incidents, on purpose, and keeps the answers.
          </p>
          <ul className="facts mono" aria-label="At a glance">
            <li>
              <b>5</b> services in Java and Python
            </li>
            <li>
              <b>12</b> faults with a known cause
            </li>
            <li>
              <b>3 of 4</b> unseen faults solved first time
            </li>
            <li>
              <b>0</b> claims without evidence
            </li>
          </ul>
        </section>

        <Chapter n="01" label="The problem" title="Everyone says their AI finds root causes. Nobody shows the score." world="story">
          <p className="big">
            When production breaks, the first hour goes on one question: what changed? AI tools now promise to answer it.
          </p>
          <p>
            But a real outage has no answer key. You cannot score an investigator on incidents whose cause nobody is sure
            of, and an answer that sounds confident is not the same as an answer that is right.
          </p>
          <blockquote className="pull" data-reveal>
            So the idea is simple. Cause the failure yourself, write down what you did, and only then ask the AI.
          </blockquote>
        </Chapter>

        <Chapter n="02" label="Where it started" title="The first version looked like it worked. It did not." world="faults">
          <p>
            CleanLogs began as a 36-hour hackathon prototype in 2025: six Flask services, an ELK stack, and a pipeline
            that looked for latency spikes. Before rebuilding anything, the old code was measured.
          </p>
          <ul className="contrast">
            <li className="glass" data-reveal>
              <span className="mono">Its spike detector found</span>
              <b>51 of 487</b>
              <span>spikes in its own test data</span>
            </li>
            <li className="glass" data-reveal>
              <span className="mono">With every spike removed, it still flagged</span>
              <b>74 of 93</b>
              <span>series as broken</span>
            </li>
          </ul>
          <p>
            Its logs were never shipped, and one alert rule could never fire. That set the rule for the rebuild:{" "}
            <strong>nothing counts as working until it is scored against faults with a known cause.</strong>
          </p>
        </Chapter>

        <Chapter n="03" label="The system" title="A food delivery platform, built to be broken" world="replay">
          <p>
            Ordering food touches everything an outage can hit: a web request, prices, a payment provider, a database, a
            queue and work done later. Order and payment run in Java with Spring Boot. Restaurant, delivery and
            notification run in Python with FastAPI. One order is one trace across both languages and Kafka.
          </p>
          <Flow />
          <div className="choices">
            <div className="glass" data-reveal>
              <b>Faults look like real ones</b>
              <p>
                Slow networks and cut connections go through Toxiproxy, limits through Docker, and bad releases arrive as a
                new version of a service, like a real deploy. The detector and the investigator are never told.
              </p>
            </div>
            <div className="glass" data-reveal>
              <b>Faults must hurt someone</b>
              <p>
                Each fault records what customers felt. A fault that harms nobody is rejected, because a test that cannot
                fail proves nothing.
              </p>
            </div>
            <div className="glass" data-reveal>
              <b>The AI runs on a plan, not a key</b>
              <p>
                The investigator runs through Claude Code with the sign-in on the machine. No API key, and only the tools
                it is given.
              </p>
            </div>
          </div>
        </Chapter>

        <Chapter n="04" label="Detection" title="Catching every fault without crying wolf" world="scorecard">
          <p>
            Three detectors watch the telemetry: one for how fast errors use up their budget, one that learns normal latency
            with extreme value statistics, and one for new or repeating log patterns. Related alerts become one incident.
          </p>
          <Bars
            title="Faults detected"
            bars={[
              ["Fixed threshold", 7, 12],
              ["2025 prototype", 11, 12],
              ["CleanLogs", 12, 12, true],
            ]}
          />
          <Bars
            title="Alerts that were right"
            bars={[
              ["Fixed threshold", 15, 15],
              ["2025 prototype", 54, 111],
              ["CleanLogs", 35, 36, true],
            ]}
          />
          <p className="soft">
            The old prototype found 11 of 12 faults, which looks excellent, until you see that it also raised alarms in
            every harmless run. That is why the scorecard always shows both numbers.
          </p>
        </Chapter>

        <Chapter n="05" label="The investigator" title="An AI that has to show its evidence" world="replay">
          <ul className="rules">
            <li data-reveal>
              <b>Eight read-only tools.</b> No files, no shell, no web. A run with any other tool is stopped before it can
              use it.
            </li>
            <li data-reveal>
              <b>Every claim cites numbered lines.</b> A claim that cites a missing line, or a number its lines do not
              contain, is sent back. After two tries it is removed.
            </li>
            <li data-reveal>
              <b>Four faults were held back.</b> The tools and instructions were improved on eight faults. The other four
              were investigated once, at the end, as a fair test.
            </li>
          </ul>
          <div className="score-row">
            <div className="glass" data-reveal>
              <span className="mono">First try, tuning faults</span>
              <b>4 of 8</b>
            </div>
            <div className="glass" data-reveal>
              <span className="mono">After fixes, tuning faults</span>
              <b>8 of 8</b>
            </div>
            <div className="glass gold" data-reveal>
              <span className="mono">Held back, never tuned on</span>
              <b>3 of 4</b>
            </div>
          </div>
          <p>
            The jump from 4 to 8 came from two fixes, not from luck. The answer key was unclear for three faults, so one
            naming rule was written for all of them, held-back faults included, before those were run. And one tool hid
            the clue: failed calls took 44 ms and good ones 54 ms, but the tool mixed them together.
          </p>
          <p>
            Each fault was also investigated with 200 planted log lines that blamed something else. No answer named what
            they blamed. A median investigation took 28 seconds, and all 24 would have cost $3.37 at API prices.
          </p>
        </Chapter>

        <Chapter n="06" label="What went wrong" title="The misses, kept in the open" world="faults">
          <ul className="misses">
            <li className="glass" data-reveal>
              <b>One unseen fault was missed.</b>
              <span>
                When connections to the restaurant were cut mid-answer, Claude found the right service and the empty answers,
                but called it a wrong setting. That misses the target of 80% in the top three. It was left as it is.
              </span>
            </li>
            <li className="glass" data-reveal>
              <b>Two false alarms in a quiet day.</b>
              <span>
                A 24-hour run with no faults raised six incidents. Four came from other heavy work on the same laptop and
                are left out. The other two are real false alarms, against a target of one.
              </span>
            </li>
            <li className="glass" data-reveal>
              <b>The investigator always has an answer.</b>
              <span>
                Asked about one of those false alarms, it blamed a table lock. Nothing was broken. It does not yet know how to
                say that nothing is wrong.
              </span>
            </li>
          </ul>
        </Chapter>

        <Chapter n="07" label="Bugs worth telling" title="The lab kept catching the builder" world="story">
          <ul className="lessons">
            <Lesson
              problem="Payment calls landed in other orders' traces"
              found="One order looked right, so the test passed. Counting showed 67 traces with no provider call and some with ten."
              fix="Java's HTTP client asked for an HTTP/2 upgrade that Python did not speak. Switched clients, and the test now sends ten orders over shared connections."
            />
            <Lesson
              problem="Three faults did not do what their names said"
              found="Dropped connections failed no orders. The CPU limit barely slowed payments. The memory leak never ran out of memory."
              fix="Every fault now measures the harm it does, and a fault with no harm is rejected."
            />
            <Lesson
              problem="The investigator could read the answer"
              found="Service addresses named the fault tool, and calls still running at detection time showed their final length."
              fix="Addresses are cleaned, and every query ignores work that had not finished yet."
            />
            <Lesson
              problem="The first real run had no limits"
              found="On Windows, a wrapper script cut the command at the first line break, so the tool limits were lost."
              fix="Instructions go in a file, the program starts directly, and a wrong tool stops the run at its first event."
            />
          </ul>
        </Chapter>

        <Chapter n="08" label="Next" title="What comes after" world="scorecard">
          <ul className="rules">
            <li data-reveal>
              <b>Let the investigator say nothing is wrong,</b> and score that too.
            </li>
            <li data-reveal>
              <b>Wait out short blips</b> before opening an incident, to cut false alarms.
            </li>
            <li data-reveal>
              <b>Record every fault several times,</b> so each score comes with a range.
            </li>
          </ul>
        </Chapter>

        <section className="finale" data-world="end" aria-labelledby="study-end">
          <p className="kicker mono">See it</p>
          <h2 id="study-end" className="display" data-reveal>
            Watch it <em>work.</em>
          </h2>
          <div className="finale-actions">
            <Link className="btn solid big magnet" href="/#replay">
              Replay an incident
            </Link>
            <a className="btn big magnet" href="https://github.com/pixmania2/CleanLogs">
              Read the code
            </a>
          </div>
        </section>
      </main>
      <footer>Every number on this page comes from the project&apos;s scorecard, investigator results and development log.</footer>
    </>
  );
}

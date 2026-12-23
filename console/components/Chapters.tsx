import type { ReactNode } from "react";

import { Flow } from "@/components/Flow";
import { Split } from "@/components/Split";

/** A chapter of the story: a label that stays beside it, a line that draws as you read, and the text. */
function Chapter({ id, label, title, world, children }: { id: string; label: string; title: string; world: string; children: ReactNode }) {
  return (
    <section className="chapter" id={id} data-world={world} aria-labelledby={`${id}-title`}>
      <div className="chapter-side">
        <span className="kicker mono">{label}</span>
        <span className="chapter-line" data-draw aria-hidden="true" />
      </div>
      <div className="chapter-body">
        <Split id={`${id}-title`} text={title} />
        {children}
      </div>
    </section>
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

export function Problem() {
  return (
    <Chapter id="problem" label="The problem" title="Everyone says their AI finds root causes. Nobody shows the score." world="story">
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
  );
}

export function Origin() {
  return (
    <Chapter id="origin" label="Where it started" title="The first version looked like it worked. It did not." world="faults">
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
  );
}

export function System() {
  return (
    <Chapter id="system" label="The system" title="A food delivery platform, built to be broken" world="replay">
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
  );
}

export function Investigator() {
  return (
    <Chapter id="investigator" label="The investigator" title="An AI that has to show its evidence" world="replay">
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
  );
}

export function Misses() {
  return (
    <Chapter id="misses" label="What went wrong" title="The misses, kept in the open" world="faults">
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
  );
}

export function Bugs() {
  return (
    <Chapter id="bugs" label="Bugs worth telling" title="The lab kept catching the builder" world="story">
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
  );
}

export function Outlook() {
  return (
    <Chapter id="next" label="Next" title="What comes after" world="scorecard">
      <ul className="rules">
        <li data-reveal>
          <b>Fixes that a person approves.</b> An agent proposes one, and nothing changes until someone says yes.
        </li>
        <li data-reveal>
          <b>Notice work that silently stops.</b> Today the detector closes such an incident while orders are still being lost.
        </li>
        <li data-reveal>
          <b>Show the investigator what its log tool hides,</b> then test it on faults it has not seen.
        </li>
      </ul>
    </Chapter>
  );
}

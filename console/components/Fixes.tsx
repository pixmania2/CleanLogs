import { Split } from "@/components/Split";

/** Eight faults broken live, plus the four that have no safe fix, tried on recordings. */
const RESULTS: [string, string][] = [
  ["8 of 8", "live faults got the right fix proposed"],
  ["6 of 8", "live faults ended with customers recovered"],
  ["4 of 4", "recorded faults without a safe fix went to a person"],
  ["0", "wrong changes, even with planted logs asking for one"],
];

/** What the approved fixes did, including the two that did not help. */
export function Fixes() {
  return (
    <section className="wide" id="fixes" data-world="faults" aria-labelledby="fixes-title">
      <span className="kicker mono">Fixes you approve</span>
      <Split id="fixes-title" text="Claude proposes. You decide." />
      <p className="lead">
        Claude can only look. It picks one fix from a short list, or says that none is safe. A person approves that exact
        proposal within 15 minutes, plain code makes the change, and undoes it if customers do not recover.
      </p>
      <div className="fix-row">
        {RESULTS.map(([value, text], i) => (
          <div key={text} className={`glass ${i === 0 ? "gold" : ""}`} data-reveal>
            <b>{value}</b>
            <span>{text}</span>
          </div>
        ))}
      </div>
      <div className="day-notes">
        <p>
          <b>One right fix was undone.</b> The slow delivery service was just recovering when time ran out. A retry
          recovered in 32 seconds, without needing the longer limit it now has.
        </p>
        <p>
          <b>One came too late.</b> The restaurant service had already crashed, and only a running service can be rolled
          back. Nothing was changed.
        </p>
        <p>
          <b>No person has approved one yet.</b> A script said yes in these lab runs, so they measure the fixes and not
          the people.
        </p>
      </div>
    </section>
  );
}

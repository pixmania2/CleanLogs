import Link from "next/link";

/** The last screen: one huge line and the two things to do next. */
export function Finale() {
  return (
    <section className="finale" data-world="end" aria-labelledby="finale-title">
      <p className="kicker mono">Your turn</p>
      <h2 id="finale-title" className="display" data-reveal>
        Break it <em>yourself.</em>
      </h2>
      <p className="finale-lead">Twelve faults, one command, and an AI that has to show its evidence.</p>
      <div className="finale-actions">
        <a className="btn solid big magnet" href="#replay">
          Replay an incident
        </a>
        <Link className="btn big magnet" href="/case-study/">
          Read the case study
        </Link>
        <a className="btn big magnet" href="https://github.com/pixmania2/CleanLogs">
          Read the code
        </a>
      </div>
      <code className="mono run">docker compose up --build --detach --wait</code>
    </section>
  );
}

const STEPS: [string, string, string][] = [
  ["Fault lab", "Sends customer traffic and breaks one thing, from outside the services", "k6 · Toxiproxy · Docker"],
  ["Platform", "Five services take an order from checkout to delivery", "Spring Boot · FastAPI · Postgres · Kafka"],
  ["Telemetry", "Every request leaves logs, metrics and one trace per order", "OpenTelemetry · ClickHouse"],
  ["Detector", "Learns what normal looks like and opens one incident per problem", "Python · error budgets · extreme values"],
  ["Investigator", "Claude reads telemetry with eight read-only tools and must cite its evidence", "Claude · MCP"],
  ["Scorecard", "Compares every alert and every answer with what was really broken", "Python"],
];

/** How a fault travels through the system, as a numbered chain that reads on any screen. */
export function Flow() {
  return (
    <figure className="flow">
      <ol>
        {STEPS.map(([name, what, tools], i) => (
          <li key={name} className="glass" data-reveal style={{ transitionDelay: `${i * 70}ms` }}>
            <span className="mono flow-n">{String(i + 1).padStart(2, "0")}</span>
            <b>{name}</b>
            <span>{what}</span>
            <small className="mono">{tools}</small>
          </li>
        ))}
      </ol>
      <figcaption className="mono">The fault lab writes down the true cause. Only the scorecard reads it.</figcaption>
    </figure>
  );
}

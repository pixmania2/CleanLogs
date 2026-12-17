import data from "@/data/incidents.json";

/** One recorded fault, as `faultlab console-data` exports it. */
export type Alert = [seconds: number, service: string, operation: string, reason: string];

export type Claim = { statement: string; evidence: string[] };

export type Cause = { component: string; type: string; explanation: string; claims: Claim[] };

export type Chart = {
  measure: "failed" | "slowest" | "handled";
  service: string;
  operation: string;
  seconds: number[];
  values: number[];
};

export type Incident = {
  name: string;
  description: string;
  kind: string;
  held_back: boolean;
  injected: number;
  alerts: Alert[];
  true_cause: [service: string, type: string];
  rank: number | null;
  answer: { causes: Cause[]; next_step: string };
  evidence: Record<string, string>;
  seconds: number;
  tool_calls: number;
  harm: {
    failed: number;
    undelivered: number;
    slowest: string;
    healthy_p95_ms: number;
    fault_p95_ms: number;
  };
  chart: Chart;
};

export const INCIDENTS = data as unknown as Incident[];

export const FAULTS: Record<string, string> = {
  "failing-payment-release": "Payment crashes on small orders",
  "wrong-timeout": "Timeout set too short",
  "slow-delivery-consumer": "Slow delivery release",
  "restaurant-memory-leak": "Restaurant leaks memory",
  "broken-event-format": "Events in a new format",
  "payment-provider-down": "Payment provider down",
  "slow-payment-provider": "Slow payment provider",
  "slow-database-network": "Slow database network",
  "dropped-connections": "Connections cut off",
  "missing-index": "Missing database index",
  "connection-pool-exhausted": "Locked payments table",
  "cpu-starved-payment": "Payment starved of CPU",
};

export type Family = "release" | "network" | "limits";

export const FAMILY_NAMES: Record<Family, string> = {
  release: "Bad release",
  network: "Network",
  limits: "Database or machine",
};

export function familyOf(incident: Incident): Family {
  if (incident.kind === "release") return "release";
  if (incident.kind === "network" || incident.kind === "outage") return "network";
  return "limits";
}

const ORDER: Family[] = ["release", "network", "limits"];

/** The faults grouped by family, the same order everywhere on the page. */
export const DECK = [...INCIDENTS].sort(
  (a, b) => ORDER.indexOf(familyOf(a)) - ORDER.indexOf(familyOf(b)),
);

export const byName = (name: string) => INCIDENTS.find((incident) => incident.name === name)!;

export const isRight = (incident: Incident) => incident.rank === 1;

export const percent = (share: number) => `${Math.round(share * 100)}%`;

export function duration(ms: number): string {
  if (ms >= 10_000) return `${Math.round(ms / 1000)} s`;
  if (ms >= 1000) return `${(ms / 1000).toFixed(1)} s`;
  return `${Math.round(ms)} ms`;
}

/** How much the fault hurt customers, in a few words. */
export function shortHarm({ harm }: Incident): string {
  if (harm.undelivered > 0.05) return `${percent(harm.undelivered)} of orders lost`;
  if (harm.failed > 0.05) return `${percent(harm.failed)} of requests fail`;
  return `Slowest: ${duration(harm.healthy_p95_ms)} → ${duration(harm.fault_p95_ms)}`;
}

export function harmSentence({ harm }: Incident): string {
  if (harm.undelivered > 0.05) return `${percent(harm.undelivered)} of orders were not delivered`;
  if (harm.failed > 0.05) return `${percent(harm.failed)} of requests failed`;
  return `the slowest requests went from ${duration(harm.healthy_p95_ms)} to ${duration(harm.fault_p95_ms)}`;
}

/** An alert in plain words. */
export function symptom([, , operation, reason]: Alert): string {
  const slow = reason.match(/about (\d+) ms/);
  if (slow) return `${operation} is slow, about ${duration(Number(slow[1]))}`;
  if (reason.startsWith("Failing")) return `${operation} is failing`;
  if (operation.startsWith("Skipped")) return "Events that cannot be read";
  return "An error keeps repeating";
}

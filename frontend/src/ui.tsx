import type { Citation, TraceStep } from "./api";

const LABEL: Record<string, string> = {
  RESOLVED: "Resolved", PENDING_APPROVAL: "Waiting for approval", ESCALATED: "With a specialist",
  ANALYZING: "Analyzing", OPEN: "Open", IN_PROGRESS: "In progress", CLOSED: "Closed",
  AUTO_RESOLVE: "Auto-resolve", ESCALATE: "Escalate",
};
const TONE: Record<string, string> = {
  RESOLVED: "ok", AUTO_RESOLVE: "ok", PENDING_APPROVAL: "hum", ESCALATED: "bad", ESCALATE: "bad",
};

export function StatusBadge({ status }: { status: string | null }) {
  if (!status) return null;
  return <span className={`badge ${TONE[status] ?? ""}`}>{LABEL[status] ?? status}</span>;
}

export function Citations({ items }: { items: Citation[] }) {
  return (
    <div className="cites">
      {items.map((c) => (
        <details key={c.id}>
          <summary><b>[{c.id}]</b> {c.title} › {c.section} <span className="muted">v{c.version}</span></summary>
          <p>{c.text}</p>
        </details>
      ))}
    </div>
  );
}

export function Trace({ steps }: { steps: TraceStep[] }) {
  return (
    <ol className="trace">
      {steps.map((s, i) => (
        <li key={i} className={s.fired ? "fired" : s.gate.startsWith("Rules evaluated") ? "eval" : ""}>
          <span className="g">{s.gate}</span>
          <span className="r">{s.rule}</span>
          <span className="n">{s.fired ? "← decided here" : s.note}</span>
        </li>
      ))}
    </ol>
  );
}

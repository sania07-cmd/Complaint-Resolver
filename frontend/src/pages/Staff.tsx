import { useEffect, useState } from "react";
import { api, day, post, rs, type Ticket, type TicketRow, type User } from "../api";
import { Citations, StatusBadge, Trace } from "../ui";
import Evaluation from "./Evaluation";
import Audit from "./Audit";

const FILTERS = [
  { key: "PENDING_APPROVAL", label: "Needs approval" },
  { key: "ESCALATED", label: "Escalated" },
  { key: "RESOLVED", label: "Resolved" },
  { key: "", label: "All" },
];

export default function Staff({ user }: { user: User }) {
  const [tab, setTab] = useState<"queue" | "eval" | "audit">("queue");
  return (
    <div className="staff">
      <nav className="tabs">
        <button className={tab === "queue" ? "on" : ""} onClick={() => setTab("queue")}>Ticket queue</button>
        <button className={tab === "eval" ? "on" : ""} onClick={() => setTab("eval")}>Evaluation</button>
        <button className={tab === "audit" ? "on" : ""} onClick={() => setTab("audit")}>Audit log</button>
      </nav>
      {tab === "queue" && <Queue user={user} />}
      {tab === "eval" && <Evaluation />}
      {tab === "audit" && <Audit />}
    </div>
  );
}

function Queue({ user }: { user: User }) {
  const [filter, setFilter] = useState("PENDING_APPROVAL");
  const [rows, setRows] = useState<TicketRow[]>([]);
  const [sel, setSel] = useState<Ticket | null>(null);
  const [reason, setReason] = useState("");
  const [msg, setMsg] = useState("");

  const load = () => api<TicketRow[]>(`/tickets${filter ? `?status=${filter}` : ""}`).then(setRows);
  useEffect(() => { load(); }, [filter]);
  const open = (id: string) => { setMsg(""); setReason(""); api<Ticket>(`/tickets/${id}`).then(setSel); };

  async function act(kind: "approve" | "reject") {
    if (!sel) return;
    setMsg("");
    try {
      const r = await post<{ result?: { refund_id?: string; why?: string } }>(`/tickets/${sel.ticket_id}/${kind}`, kind === "reject" ? { reason } : undefined);
      const done = kind === "approve" ? `Approved${r.result?.refund_id ? ` · refund ${r.result.refund_id} created` : ""}${r.result?.why ? ` · ${r.result.why}` : ""}` : "Rejected · ticket moved to escalated";
      open(sel.ticket_id); load();
      setMsg(done);
    } catch (x) { setMsg((x as Error).message); }
  }

  const d = sel?.decision;
  const a = sel?.analysis as Record<string, unknown> | undefined;
  const pendingAction = sel?.actions.find((x) => x.status === "QUEUED" || x.status === "PROPOSED");
  const overLimit = user.role === "AGENT" && (pendingAction?.amount_inr ?? 0) > 25000;

  return (
    <div className="queue">
      <section className="panel">
        <div className="filters">
          {FILTERS.map((f) => (
            <button key={f.key} className={filter === f.key ? "on" : ""} onClick={() => setFilter(f.key)}>{f.label}</button>
          ))}
        </div>
        {rows.length === 0 && <p className="muted">Nothing here. Sign in as a customer and send a complaint first.</p>}
        <ul className="qlist">
          {rows.map((r) => (
            <li key={r.ticket_id}>
              <button className={sel?.ticket_id === r.ticket_id ? "on" : ""} onClick={() => open(r.ticket_id)}>
                <span className="row"><b>{r.ticket_id}</b><StatusBadge status={r.status} /></span>
                <span className="msg">{r.message}</span>
                <span className="meta">{r.customer} · {r.order_id ?? "no order"} · {r.decision_rule ?? "—"}
                  {r.action && r.action !== "NONE" ? ` · ${r.action.toLowerCase()} ${r.amount ? rs(r.amount) : ""}` : ""}
                  {r.execution === "QUEUED" ? " · payout queued" : ""}</span>
              </button>
            </li>
          ))}
        </ul>
      </section>

      <section className="panel main">
        {!sel && <p className="muted">Select a ticket to see the AI analysis, the rules that fired and the proposed action.</p>}
        {sel && d && (
          <>
            <div className="row"><h2>{sel.ticket_id}</h2><StatusBadge status={sel.status} /><span className="muted">{sel.order_id ?? "no order"} · {day(sel.created_at)}</span></div>
            <blockquote>{sel.message}</blockquote>

            <div className="grid2">
              <div className="box">
                <h3>Understanding <span className="tag llm">{String(a?.source ?? "")}</span></h3>
                <dl>
                  <dt>Intent</dt><dd>{String(a?.intent)}</dd>
                  <dt>Category</dt><dd>{String(a?.category)}</dd>
                  <dt>Sentiment</dt><dd>{String(a?.sentiment)}</dd>
                  <dt>Priority</dt><dd>{String(a?.priority)}</dd>
                  <dt>Risk flags</dt><dd>{(a?.risk_flags as string[] | undefined)?.join(", ") || "none"}</dd>
                  <dt>Confidence</dt><dd>{String(a?.confidence_case)}{a?.injection ? " · injection pattern" : ""}</dd>
                  {a?.pii_masked ? <><dt>PII</dt><dd>masked before analysis</dd></> : null}
                </dl>
              </div>
              <div className="box">
                <h3>Decision</h3>
                <dl>
                  <dt>Outcome</dt><dd><StatusBadge status={d.outcome} /></dd>
                  <dt>Deciding rule</dt><dd><b>{d.rule_fired ?? "—"}</b></dd>
                  <dt>Action</dt><dd>{d.action}{d.item ? ` · ${d.item}` : ""}</dd>
                  <dt>Amount</dt><dd>{rs(d.amount)}</dd>
                  <dt>Refund to</dt><dd>{d.refund_method ?? "—"}</dd>
                  <dt>Approver</dt><dd>{sel.approver_role ?? "—"}</dd>
                  <dt>Execution</dt><dd>{sel.execution}</dd>
                </dl>
              </div>
            </div>

            <h3>Why: decision gates in order</h3>
            <Trace steps={d.trace} />
            {d.reasons.length > 0 && <p className="muted">Rule notes: {d.reasons.join(" · ")}</p>}

            {sel.status === "PENDING_APPROVAL" && (
              <div className="approve">
                <h3>Your decision</h3>
                <p>{pendingAction ? <>Proposed: <b>{pendingAction.action_type.toLowerCase()}</b> {rs(pendingAction.amount_inr)} {pendingAction.refund_method ? `to ${pendingAction.refund_method}` : ""}</> : <>Proposed: <b>{d.action.toLowerCase()}</b> (confirm the denial)</>}</p>
                <div className="row">
                  <button onClick={() => act("approve")} disabled={overLimit}>Approve</button>
                  <input placeholder="Reason for rejecting" value={reason} onChange={(e) => setReason(e.target.value)} aria-label="Reject reason" />
                  <button className="ghost" onClick={() => act("reject")} disabled={reason.trim().length < 3}>Reject</button>
                </div>
                {overLimit && <p className="error">Above your ₹25,000 limit. An admin (Meera) must approve this one.</p>}
              </div>
            )}
            {msg && <p className="note">{msg}</p>}

            <h3>Policy cited</h3>
            {sel.citations && <Citations items={sel.citations} />}

            <h3>Conversation</h3>
            <ul className="thread">
              {sel.messages.map((m, i) => <li key={i} className={m.sender.toLowerCase()}><b>{m.sender.toLowerCase()}</b> {m.body}</li>)}
            </ul>
          </>
        )}
      </section>
    </div>
  );
}

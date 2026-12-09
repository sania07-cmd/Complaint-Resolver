/** Staff ticket queue and detail views for reviewing decisions and pending actions. */
import { useEffect, useMemo, useState } from "react";
import { api, day, post, rs, type Ticket, type TicketRow, type User } from "../api";
import type { Go } from "../App";
import { Badge, Button, Citations, Icon, Markdown, StatusBadge, Trace, age, human, initials, slaTone } from "../ui";

const TABS = [
  { key: "PENDING_APPROVAL", label: "Pending approval" },
  { key: "ESCALATED", label: "Escalated" },
  { key: "RESOLVED", label: "Auto-resolved" },
  { key: "", label: "All" },
];

/* ---------- queue ---------- */
/** Load staff-visible tickets and provide status, text, and age-order filtering. */
export function Queue({ go }: { go: Go }) {
  const [all, setAll] = useState<TicketRow[] | null>(null);
  const [tab, setTab] = useState("PENDING_APPROVAL");
  const [q, setQ] = useState("");
  const [oldest, setOldest] = useState(true);
  useEffect(() => { api<TicketRow[]>("/tickets").then(setAll); }, []);

  /** Count tickets in one status tab, with an empty key representing the full queue. */
  const count = (k: string) => (all ?? []).filter((r) => !k || r.status === k).length;
  // Search across ticket/customer/order/category text, then sort the filtered copy by age.
  const rows = useMemo(() => {
    const needle = q.trim().toLowerCase();
    const r = (all ?? []).filter((x) => (!tab || x.status === tab)
      && (!needle || `${x.ticket_id} ${x.customer} ${x.order_id ?? ""} ${x.message} ${x.category ?? ""}`.toLowerCase().includes(needle)));
    return r.sort((a, b) => (oldest ? 1 : -1) * (new Date(a.created_at).getTime() - new Date(b.created_at).getTime()));
  }, [all, tab, q, oldest]);

  return (
    <div className="page">
      <div className="page-heading"><div><p className="eyebrow">COMPLAINT OPERATIONS</p><h1>Ticket queue</h1><p>Review decisions that need a human.</p></div><div className="live-indicator"><span /> Live queue</div></div>
      <div className="tabs">{TABS.map((t) => <button className={tab === t.key ? "active" : ""} onClick={() => setTab(t.key)} key={t.label}>{t.label}<span>{all ? count(t.key) : "…"}</span></button>)}</div>
      <section className="table-card">
        <div className="toolbar">
          <div className="search"><Icon name="search" /><input placeholder="Search tickets, customers, orders…" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search" /></div>
          <label>Sort: <select value={oldest ? "old" : "new"} onChange={(e) => setOldest(e.target.value === "old")}><option value="old">Oldest first</option><option value="new">Newest first</option></select></label>
        </div>
        <div className="responsive-table">
          <table>
            <thead><tr><th>Ticket</th><th>Customer</th><th>Category</th><th>Amount</th><th>Outcome</th><th>Deciding rule</th><th>Age</th><th /></tr></thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.ticket_id} onClick={() => go("staff-ticket", r.ticket_id)}>
                  <td><code>{r.ticket_id}</code></td>
                  <td><div className="customer-cell"><span>{initials(r.customer)}</span><b>{r.customer}</b></div></td>
                  <td>{r.category ?? "—"}</td>
                  <td>{r.amount ? rs(r.amount) : "—"}</td>
                  <td><StatusBadge status={r.status} />{r.execution === "QUEUED" && <> <Badge tone="blue">payout queued</Badge></>}</td>
                  <td>{r.decision_rule ? <Badge tone={/R1[0-9]|R2[0-2]/.test(r.decision_rule) ? "risk" : "neutral"}>{r.decision_rule}</Badge> : "—"}</td>
                  <td><span className={`sla ${slaTone(r.created_at)}`} />{age(r.created_at)}</td>
                  <td><Icon name="arrow" /></td>
                </tr>
              ))}
            </tbody>
          </table>
          {all && rows.length === 0 && <p className="empty">{all.length === 0 ? "No tickets yet. Sign in as a customer and send a complaint first." : "Nothing matches."}</p>}
        </div>
      </section>
    </div>
  );
}

/* ---------- ticket detail: customer | decision | action ---------- */
/** Show the ticket evidence and decision trace, then allow an authorized staff action. */
export function StaffTicket({ id, user, go }: { id: string; user: User; go: Go }) {
  const [t, setT] = useState<Ticket | null>(null);
  const [note, setNote] = useState("");
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);
  /** Refresh the selected ticket from the API after initial load or an action. */
  const load = () => api<Ticket>(`/tickets/${id}`).then(setT);
  useEffect(() => { setMsg(null); setNote(""); load().catch((x) => setMsg({ ok: false, text: x.message })); }, [id]);

  if (!t) return <div className="boot">{msg ? msg.text : "Loading…"}</div>;
  const d = t.decision;
  const a = (t.analysis ?? {}) as Record<string, unknown>;
  const flags = (a.risk_flags as string[] | undefined) ?? [];
  const pending = t.actions.find((x) => x.status === "QUEUED" || x.status === "PROPOSED");
  const amount = pending?.amount_inr ?? d?.amount ?? 0;
  const actionName = (pending?.action_type ?? d?.action ?? "NONE").toLowerCase();
  const overLimit = user.role === "AGENT" && amount > 25000;
  const isPending = t.status === "PENDING_APPROVAL";

  /** Approve or reject the pending action and refresh the ticket after the server responds. */
  async function act(kind: "approve" | "reject") {
    setBusy(true); setMsg(null);
    try {
      const r = await post<{ result?: { refund_id?: string; why?: string } }>(`/tickets/${t!.ticket_id}/${kind}`, kind === "reject" ? { reason: note } : undefined);
      setMsg({ ok: true, text: kind === "approve" ? `Approved${r.result?.refund_id ? ` · refund ${r.result.refund_id} created` : ""}${r.result?.why ? ` · ${r.result.why}` : ""}` : "Rejected · ticket moved to escalated" });
      await load();
    } catch (x) { setMsg({ ok: false, text: (x as Error).message }); } finally { setBusy(false); }
  }

  return (
    <div className="staff-detail-page">
      <div className="staff-detail-head">
        <button className="back-link" onClick={() => go("queue")}>← Ticket queue</button>
        <div><code>{t.ticket_id}</code><StatusBadge status={t.status} /><Badge>{age(t.created_at)} old</Badge></div>
        <span>{t.order_id ?? "No order"} · {day(t.created_at)}</span>
      </div>
      <div className="three-panels">
        <section className="panel customer-panel">
          <div className="panel-title"><p className="eyebrow">01 · CUSTOMER</p><h2>What happened</h2></div>
          <div className="customer-message"><span>MESSAGE</span><p>“{t.message}”</p></div>
          <h3>Order</h3>
          <div className="evidence-row"><div><b>{t.order_id ?? "No specific order"}</b>{d?.item && <small>{d.item}</small>}</div></div>
          <h3>Conversation</h3>
          <div className="thread">
            {t.messages.map((m, i) => {
              const s = m.sender.toLowerCase();
              return <div key={i}><span className={s === "customer" ? "" : "ai-avatar"}>{s === "customer" ? "C" : s === "ai" ? "AI" : "A"}</span><p><b>{s}</b><small><Markdown text={m.body} inlineOnly /></small></p></div>;
            })}
          </div>
        </section>

        <section className="panel decision-panel">
          <div className="panel-title"><p className="eyebrow">02 · DECISION</p><h2>How the system decided</h2></div>
          <div className="understood">
            <div className="subhead"><h3>Understood</h3><Badge tone="purple">{String(a.source ?? "AI")}</Badge></div>
            <div className="understood-grid">
              <span>Intent <b>{String(a.intent ?? "—")}</b></span><span>Category <b>{String(a.category ?? "—")}</b></span>
              <span>Sentiment <b>{String(a.sentiment ?? "—")}</b></span><span>Risk flags <b>{flags.length ? flags.join(", ") : "None"}</b></span>
            </div>
            <div className="confidence"><span>Confidence <b>{String(a.confidence_case ?? "—")}</b>{a.injection ? " · injection pattern flagged" : ""}{a.pii_masked ? " · PII masked" : ""}</span></div>
          </div>
          {d && <>
            <div className="subhead"><h3>Rule trace</h3><Badge>CODE</Badge></div>
            <p className="trace-note">{d.trace.length} steps · deterministic · deciding rule <b>{d.rule_fired ?? "—"}</b></p>
            <Trace steps={d.trace} />
            {d.reasons.length > 0 && <p className="trace-note">Rule notes: {d.reasons.join(" · ")}</p>}
          </>}
          {t.citations && t.citations.length > 0 && <>
            <div className="subhead policy-head"><h3>Policy cited</h3><span>{t.citations.length} sources</span></div>
            <Citations items={t.citations} firstOpen={false} />
          </>}
        </section>

        <section className="panel action-panel">
          <div className="panel-title"><p className="eyebrow">03 · ACTION</p><h2>Review &amp; act</h2></div>
          {!isPending ? (
            <div className="approved-state">
              <span><Icon name={t.status === "RESOLVED" ? "check" : "shield"} size={28} /></span>
              <h2>{t.status === "RESOLVED" ? "Resolved" : t.status === "ESCALATED" ? "With a specialist" : t.status}</h2>
              <p>{amount > 0 ? `${rs(amount)} ${actionName}` : "No payout on this ticket."}{t.execution ? ` · execution ${t.execution.toLowerCase()}` : ""}</p>
              {t.actions.map((x) => <div key={x.id}><small>{x.action_type} · {x.status}</small>{x.refund_method && <code>{x.refund_method}</code>}</div>)}
              <Button kind="secondary" className="full" onClick={() => go("queue")}>Return to queue</Button>
            </div>
          ) : <>
            <div className="proposed"><span>PROPOSED ACTION</span><h1>{actionName.charAt(0).toUpperCase() + actionName.slice(1)}</h1><strong>{rs(amount)}</strong><p>{pending?.refund_method ? `to ${human(pending.refund_method)}` : d?.refund_method ? `to ${human(d.refund_method)}` : ""}</p></div>
            <div className="approval-info"><div><span>Approver required</span><b>{t.approver_role ?? "Agent"}</b></div><div><span>Your approval limit</span><b>{user.role === "ADMIN" ? "No limit" : "₹25,000"}</b></div></div>
            <div className="field-label">REPLY SENT TO CUSTOMER<div className="reply" style={{ marginTop: 6 }}><Markdown text={t.reply ?? ""} /></div></div>
            <label className="field-label">NOTE / REASON <span>Required to reject</span><textarea rows={3} value={note} onChange={(e) => setNote(e.target.value)} placeholder="Add context for the audit log…" /></label>
            <div className="action-buttons">
              <Button className="full" disabled={busy || overLimit} onClick={() => act("approve")}><Icon name="check" /> Approve {rs(amount)}</Button>
              <div><Button kind="secondary" disabled={busy || note.trim().length < 3} onClick={() => act("reject")}>Reject &amp; escalate</Button></div>
            </div>
            {overLimit && <p className="inline-error">Above your ₹25,000 limit. An admin must approve this one.</p>}
            <p className="audit-note"><Icon name="shield" /> Your action and note are added to the audit log.</p>
          </>}
          {msg && <p className={msg.ok ? "inline-note" : "inline-error"}>{msg.text}</p>}
        </section>
      </div>
    </div>
  );
}

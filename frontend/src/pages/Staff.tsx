/** Staff ticket queue and detail views for reviewing decisions and pending actions. */
import { useEffect, useMemo, useState } from "react";
import { api, day, post, rs, type Ticket, type TicketRow, type User } from "../api";
import type { Go } from "../App";
import { Badge, Button, Citations, Icon, Markdown, Photo, StatusBadge, Trace, age, human, initials, slaTone } from "../ui";

const TABS = [
  { key: "PENDING_APPROVAL", label: "Pending approval" },
  { key: "ESCALATED", label: "Escalated" },
  { key: "AWAITING_CUSTOMER", label: "Waiting on customer" },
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
  const dropped = (((a.llm ?? {}) as { dropped_flags?: { flag: string; evidence: string }[] }).dropped_flags) ?? [];
  const flags = (a.risk_flags as string[] | undefined) ?? [];
  const pending = t.actions.find((x) => x.status === "QUEUED" || x.status === "PROPOSED");
  const amount = pending?.amount_inr ?? d?.amount ?? 0;
  const actionName = (pending?.action_type ?? d?.action ?? "NONE").toLowerCase();
  const cap = t.agent_cap_inr ?? 0;
  const capText = rs(cap);
  const overLimit = user.role === "AGENT" && amount > cap;
  const isPending = t.status === "PENDING_APPROVAL";
  const doneTone = t.status === "RESOLVED" || t.status === "CLOSED" ? "" : t.status === "ESCALATED" ? "red" : "amber";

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
        <div><code>{t.ticket_id}</code><StatusBadge status={t.status} /></div>
        <span>{t.order_id ?? "No order"} · {day(t.created_at)}</span>
      </div>
      <div className="staff-banner"><StatusBanner t={t} amount={amount} actionName={actionName} overLimit={overLimit} flags={flags} /></div>
      <div className="three-panels">
        <section className="panel customer-panel">
          <div className="panel-title"><h2>Customer</h2></div>
          <div className="customer-message"><p>“{t.message}”</p></div>
          <h3>Order</h3>
          <div className="evidence-row"><div><b>{t.order_id ?? "No specific order"}</b>{d?.item && <small>{d.item}</small>}</div></div>
          {(t.photos?.length || t.decision_rule === "R2") ? <>
            <h3>Evidence <span className="evidence-count">{t.photos?.length ? `${t.photos.length} photo${t.photos.length > 1 ? "s" : ""}` : "none yet"}</span></h3>
            {t.photos?.length ? (
              <div className="evidence-photos">{t.photos.map((p) => (
                <figure key={p.id}><Photo id={p.id} alt={`Customer's photo ${p.filename ?? ""}`} />
                  <figcaption>{p.filename ?? "photo"} · {Math.max(1, Math.round(p.size_bytes / 1024))} KB · {age(p.created_at)} ago</figcaption></figure>))}
                <p className="evidence-hint">Click a photo to open it full size. Check the damage matches the item and order before approving.</p>
              </div>
            ) : <p className="evidence-hint">The customer has been asked for a photo of the damage. Nothing can be approved until it arrives.</p>}
          </> : null}
          <h3>Conversation</h3>
          <div className="thread">
            {t.messages.map((m, i) => {
              const s = m.sender.toLowerCase();
              return <div key={i}><span className={s === "customer" ? "" : "ai-avatar"}>{s === "customer" ? "C" : s === "ai" ? "AI" : "A"}</span><p><b>{s}</b>
                {m.photos && m.photos.length > 0 && <span className="bubble-photos">{m.photos.map((p) => <Photo key={p} id={p} alt="Customer's photo" />)}</span>}
                {m.body && <small><Markdown text={m.body} inlineOnly /></small>}</p></div>;
            })}
          </div>
        </section>

        <section className="panel decision-panel">
          <div className="panel-title"><h2>How it was decided</h2></div>
          <div className="understood">
            <div className="subhead"><h3>AI understood</h3><SourceBadge a={a} /></div>
            <div className="understood-grid">
              <span>Intent <b>{human(String(a.intent ?? "—"))}</b></span><span>Category <b>{human(String(a.category ?? "—"))}</b></span>
              <span>Sentiment <b>{human(String(a.sentiment ?? "—"))}</b></span><span>Risk flags <b className={flags.length ? "bad" : "ok"}>{flags.length ? flags.map(human).join(", ") : "None"}</b></span>
            </div>
            <div className="confidence"><span>Confidence <b>{String(a.confidence_case ?? "—")}</b>{a.injection ? " · injection pattern flagged" : ""}{a.pii_masked ? " · PII masked" : ""}</span></div>
            {dropped.length > 0 && <p className="trace-note">Ignored LLM flags (quote not found in message): {dropped.map((f) => `${f.flag} ("${f.evidence}")`).join(" · ")}</p>}
          </div>
          {d && <>
            <div className="subhead"><h3>Rules, checked in order</h3><span className="trace-note" style={{ margin: 0 }}>{d.trace.length} checks · deciding rule <b>{d.rule_fired ?? "—"}</b></span></div>
            <Trace steps={d.trace} tone={d.outcome === "ESCALATE" ? "risk" : d.outcome === "PENDING_APPROVAL" ? "wait" : "ok"} />
            {d.reasons.length > 0 && <p className="trace-note">Rule notes: {d.reasons.join(" · ")}</p>}
          </>}
          {t.citations && t.citations.length > 0 && <div className="policy-box">
            <div className="subhead"><h3>Policy cited</h3><span>{t.citations.length} {t.citations.length === 1 ? "source" : "sources"}</span></div>
            <Citations items={t.citations} firstOpen={false} />
          </div>}
        </section>

        <section className="panel action-panel">
          <div className="panel-title"><h2>Review and act</h2></div>
          {!isPending ? (
            <div className="approved-state">
              <span className={doneTone}><Icon name={t.status === "RESOLVED" ? "check" : "shield"} size={28} /></span>
              <h2 className={doneTone}>{t.status === "RESOLVED" ? "Resolved" : t.status === "ESCALATED" ? "With a specialist" : t.status === "AWAITING_CUSTOMER" ? "Waiting for the customer's photo" : human(t.status)}</h2>
              <p>{amount > 0 ? `${rs(amount)} ${actionName}` : "No payout on this ticket."}{t.execution ? ` · execution ${t.execution.toLowerCase()}` : ""}</p>
              {t.actions.map((x) => <div key={x.id}><small>{x.action_type} · {x.status}</small>{x.refund_method && <code>{x.refund_method}</code>}</div>)}
              <Button kind="secondary" className="full" onClick={() => go("queue")}>Return to queue</Button>
            </div>
          ) : <>
            <div className="proposed"><span>Proposed action</span><h1>{actionName.charAt(0).toUpperCase() + actionName.slice(1)}</h1><strong>{rs(amount)}</strong><p>{pending?.refund_method ? `to ${human(pending.refund_method)}` : d?.refund_method ? `to ${human(d.refund_method)}` : ""}</p></div>
            <div className="approval-info"><div><span>Approver needed</span><b>{human(t.approver_role ?? "Agent").replace(/^./, (c) => c.toUpperCase())}</b></div><div><span>Your limit</span><b className={overLimit ? "bad" : "ok"}>{user.role === "ADMIN" ? "No limit" : overLimit ? `${capText} · above limit` : `${capText} · within limit`}</b></div></div>
            {t.photos && t.photos.length > 0 && (
              <div className="evidence-check"><Icon name="camera" size={16} /><span><b>{t.photos.length} photo{t.photos.length > 1 ? "s" : ""} attached.</b> Review the evidence (left panel) before you approve.</span></div>
            )}
            <div className="field-label">Reply sent to customer <ReplyBadge a={a} /><div className="reply" style={{ marginTop: 6 }}><Markdown text={t.reply ?? ""} /></div></div>
            <label className="field-label">Note <span>Required to reject</span><textarea rows={3} value={note} onChange={(e) => setNote(e.target.value)} placeholder="Add context for the audit log…" /></label>
            <div className="action-buttons">
              <Button kind="approve" className="full" disabled={busy || overLimit} onClick={() => act("approve")}><Icon name="check" /> Approve {rs(amount)}</Button>
              <div><Button kind="reject" disabled={busy || note.trim().length < 3} onClick={() => act("reject")}>Reject and escalate</Button></div>
            </div>
            {overLimit && <p className="inline-error">Above your {capText} limit. An admin must approve this one.</p>}
            <p className="audit-note"><Icon name="shield" /> Your action and note are added to the audit log.</p>
          </>}
          {msg && <p className={msg.ok ? "inline-note" : "inline-error"}>{msg.text}</p>}
        </section>
      </div>
    </div>
  );
}

/** Which model understood the message: model + latency, or the baseline (amber when it was a fallback). */
function SourceBadge({ a }: { a: Record<string, unknown> }) {
  const src = String(a.source ?? "");
  const llm = (a.llm ?? {}) as { model?: string; latency_ms?: number; error?: string; cached?: boolean };
  if (src.startsWith("llm:")) return <Badge tone="purple" long>{llm.model ?? src.slice(4)}{llm.cached ? " · cached" : llm.latency_ms != null ? ` · ${llm.latency_ms} ms` : ""}</Badge>;
  if (src.includes("fallback")) return <span title={llm.error}><Badge tone="amber" long>keyword baseline · LLM fallback</Badge></span>;
  return <Badge>{src || "keyword baseline"}</Badge>;
}

/** One coloured line that says where the ticket stands: amber waiting, red escalated, green resolved. */
function StatusBanner({ t, amount, actionName, overLimit, flags }: { t: Ticket; amount: number; actionName: string; overLimit: boolean; flags: string[] }) {
  const d = t.decision;
  const why = (d?.reasons ?? []).join("; ");
  let tone = "grey", title = human(t.status).replace(/^./, (c) => c.toUpperCase()), detail = "";
  if (t.status === "PENDING_APPROVAL") {
    tone = "amber"; title = "Waiting for approval";
    detail = t.execution === "QUEUED" || t.execution === "SHADOW"
      ? `Rules approved ${amount > 0 ? `a ${rs(amount)} ` : ""}${actionName}. Cash refunds always need a person.`
      : `Rule ${t.decision_rule ?? "—"} needs a person to check this${why ? `: ${why}` : ""}.`;
    if (overLimit) detail += ` It is above your ${rs(t.agent_cap_inr ?? 0)} limit, so an admin must approve.`;
  } else if (t.status === "AWAITING_CUSTOMER") {
    tone = "amber"; title = "Waiting for the customer";
    detail = `Rule ${t.decision_rule ?? "R2"}: a photo of the damage was requested. Nothing is decided or paid until it arrives and a person checks it.`;
  } else if (t.status === "ESCALATED") {
    tone = "red"; title = "With a specialist";
    detail = `Rule ${t.decision_rule ?? "—"}${flags.length ? `: ${flags.map(human).join(", ")}` : why ? `: ${why}` : ""}. No action was taken automatically.`;
  } else if (t.status === "RESOLVED" || t.status === "CLOSED") {
    tone = "green"; title = "Resolved";
    detail = amount > 0 ? `${actionName.replace(/^./, (c) => c.toUpperCase())} of ${rs(amount)} done.` : "No payout needed.";
  }
  const icon = tone === "green" ? <path d="M5 12.5l4.5 4.5L19 7.5" /> : tone === "red" ? <><path d="M12 8v5" /><path d="M12 16.5v.5" /><circle cx="12" cy="12" r="9" /></> : <><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></>;
  return (
    <div className={`status-banner ${tone}`} role="status">
      <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{icon}</svg>
      <div><b>{title}</b>{detail && <span> · {detail}</span>}</div>
      <small>{age(t.created_at)} old</small>
    </div>
  );
}

/** Who wrote the reply: the model (and it passed the safety check) or the template, with the reason. */
function ReplyBadge({ a }: { a: Record<string, unknown> }) {
  const r = (a.reply ?? null) as { source?: string; reason?: string; model?: string; cached?: boolean; rejected_draft?: string } | null;
  if (!r?.source) return null;
  if (r.source.startsWith("llm:")) return <Badge tone="purple" long>written by {r.source.slice(4)} · passed safety check{r.cached ? " · cached" : ""}</Badge>;
  const rejected = (r.reason ?? "").startsWith("draft rejected") || (r.reason ?? "").startsWith("LLM error");
  return <span title={[r.reason, r.rejected_draft ? `Rejected draft: ${r.rejected_draft}` : ""].filter(Boolean).join("\n\n")}>
    <Badge tone={rejected ? "amber" : "neutral"} long>{rejected ? "template · LLM draft rejected" : "template"}</Badge></span>;
}

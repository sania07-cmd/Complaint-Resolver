/** Staff-facing audit explorer for filtering events and verifying the hash chain. */
import { Fragment, useEffect, useMemo, useState } from "react";
import { api } from "../api";
import { Badge, Button, Icon } from "../ui";

type Ev = { id: number; ts: string; actor: string; ticket_id: string | null; event: string; payload: unknown; hash: string };
type Ver = { ok: boolean; checked: number; head?: string; broken_at_id?: number };

/** Fetch recent audit events, filter them locally, and render verification details. */
export default function Audit() {
  const [events, setEvents] = useState<Ev[] | null>(null);
  const [v, setV] = useState<Ver | null>(null);
  const [q, setQ] = useState("");
  const [actor, setActor] = useState("");
  const [open, setOpen] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => { api<Ev[]>("/audit").then(setEvents); }, []);
  /** Derive the actor filter options from the currently loaded event set. */
  const actors = useMemo(() => Array.from(new Set((events ?? []).map((e) => e.actor))), [events]);
  /** Apply both exact actor matching and case-insensitive ticket/event text matching. */
  const rows = (events ?? []).filter((e) => (!actor || e.actor === actor) && (!q || `${e.ticket_id ?? ""} ${e.event}`.toLowerCase().includes(q.toLowerCase())));
  /** Format an audit timestamp with seconds for closer event-by-event inspection. */
  const time = (iso: string) => new Date(iso).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", second: "2-digit" });

  /** Verify the server-side chain and retain the result while restoring the busy state. */
  async function verify() { setBusy(true); try { setV(await api<Ver>("/audit/verify")); } finally { setBusy(false); } }

  return (
    <div className="page">
      <div className="page-heading">
        <div><p className="eyebrow">SYSTEM INTEGRITY</p><h1>Audit log</h1><p>An append-only record of every decision and action. A database trigger blocks edits and deletes.</p></div>
        <Button icon="shield" disabled={busy} onClick={verify}>{busy ? "Verifying…" : "Verify hash chain"}</Button>
      </div>
      {v && (v.ok
        ? <div className="chain-banner"><span><Icon name="check" /></span><div><b>Chain intact · {v.checked} events verified</b><p>Every event is present and linked to the one before it. Head {v.head}</p></div><small>Verified just now</small></div>
        : <div className="error-box">Chain broken at event {v.broken_at_id}. Something has been altered.</div>)}
      <section className="table-card">
        <div className="toolbar">
          <div className="search"><Icon name="search" /><input placeholder="Filter by ticket or event…" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Filter" /></div>
          <select value={actor} onChange={(e) => setActor(e.target.value)} aria-label="Actor"><option value="">All actors</option>{actors.map((a) => <option key={a}>{a}</option>)}</select>
        </div>
        <div className="responsive-table">
          <table>
            <thead><tr><th>#</th><th>Time</th><th>Event</th><th>Actor</th><th>Ticket</th><th>Hash</th><th /></tr></thead>
            <tbody>
              {rows.map((e) => (<Fragment key={e.id}>
                <tr onClick={() => setOpen(open === e.id ? null : e.id)}>
                  <td className="mono">{e.id}</td><td>{time(e.ts)}</td><td><code>{e.event}</code></td>
                  <td><Badge tone={/ai|system/i.test(e.actor) ? "purple" : "neutral"}>{e.actor}</Badge></td>
                  <td>{e.ticket_id ? <code>{e.ticket_id}</code> : "—"}</td><td><code>{e.hash.slice(0, 10)}…</code></td><td>{open === e.id ? "⌄" : "›"}</td>
                </tr>
                {open === e.id && <tr key={`${e.id}-d`}><td colSpan={7}><pre className="mono" style={{ margin: 0, whiteSpace: "pre-wrap", wordBreak: "break-word" }}>{JSON.stringify(e.payload, null, 2)}{"\n\nhash: "}{e.hash}</pre></td></tr>}
              </Fragment>))}
            </tbody>
          </table>
          {events && rows.length === 0 && <p className="empty">No events match.</p>}
        </div>
      </section>
    </div>
  );
}

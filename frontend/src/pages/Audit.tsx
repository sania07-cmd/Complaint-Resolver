import { useEffect, useState } from "react";
import { api } from "../api";

type Ev = { id: number; ts: string; actor: string; ticket_id: string | null; event: string; payload: unknown; hash: string };

export default function Audit() {
  const [events, setEvents] = useState<Ev[]>([]);
  const [v, setV] = useState<{ ok: boolean; checked: number; head?: string; broken_at_id?: number } | null>(null);

  useEffect(() => { api<Ev[]>("/audit").then(setEvents); }, []);

  return (
    <section className="panel">
      <div className="row">
        <div>
          <h2>Audit log</h2>
          <p className="muted">Append-only: a database trigger blocks edits and deletes. Each row stores the hash of the previous one, so any tampering breaks the chain.</p>
        </div>
        <button onClick={() => api<typeof v>("/audit/verify").then(setV)}>Verify hash chain</button>
      </div>
      {v && <p className={v.ok ? "note" : "error"}>{v.ok ? `Chain intact · ${v.checked} events checked · head ${v.head}` : `Chain broken at event ${v.broken_at_id}`}</p>}
      <div className="scroll">
        <table>
          <thead><tr><th>#</th><th>Event</th><th>Actor</th><th>Ticket</th><th>Details</th><th>Hash</th></tr></thead>
          <tbody>
            {events.map((e) => (
              <tr key={e.id}>
                <td className="mono">{e.id}</td><td>{e.event}</td><td>{e.actor}</td><td className="mono">{e.ticket_id ?? "—"}</td>
                <td className="mono small">{JSON.stringify(e.payload).slice(0, 140)}</td><td className="mono">{e.hash}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

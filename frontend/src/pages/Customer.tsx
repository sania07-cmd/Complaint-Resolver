import { useEffect, useState } from "react";
import { api, day, post, rs, type Order, type Ticket, type TicketRow, type User } from "../api";
import { Citations, StatusBadge } from "../ui";

export default function Customer({ user }: { user: User }) {
  const [orders, setOrders] = useState<Order[] | null>(null);
  const [tickets, setTickets] = useState<TicketRow[]>([]);
  const [orderId, setOrderId] = useState<string | null>(null);
  const [message, setMessage] = useState(sessionStorage.getItem("sample") ?? "");
  const [result, setResult] = useState<Ticket | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  const load = () => {
    api<Order[]>("/orders").then((o) => { setOrders(o); setOrderId((cur) => cur ?? o[0]?.order_id ?? null); });
    api<TicketRow[]>("/tickets").then(setTickets);
  };
  useEffect(load, []);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true); setErr(""); setResult(null);
    try {
      setResult(await post<Ticket>("/tickets", { message, order_id: orderId }));
      load();
    } catch (x) { setErr((x as Error).message); } finally { setBusy(false); }
  }

  return (
    <div className="cust">
      <section className="panel">
        <h2>Your orders</h2>
        <p className="muted">Pick the order your complaint is about. Choosing it removes guesswork.</p>
        <div className="orders">
          {orders === null && <p className="muted">Loading your orders…</p>}
          {orders?.map((o) => (
            <button key={o.order_id} className={`order ${o.order_id === orderId ? "on" : ""}`} onClick={() => setOrderId(o.order_id)}>
              <span className="oid">{o.order_id}</span>
              <span className="items">{o.items}</span>
              <span className="meta">
                {rs(o.total_amount_inr)} · {o.payment_mode} · {o.status.toLowerCase()}
                {o.delivered_at ? ` ${day(o.delivered_at)}` : ` · due ${day(o.promised_by)}`}
              </span>
            </button>
          ))}
          {orders !== null && (
            <button className={`order ${orderId === null ? "on" : ""}`} onClick={() => setOrderId(null)}>
              <span className="oid">No specific order</span><span className="meta">general question</span>
            </button>
          )}
        </div>
      </section>

      <section className="panel main">
        <h2>Tell us what went wrong, {user.first_name}</h2>
        <form onSubmit={submit} className="complaint">
          <textarea value={message} onChange={(e) => setMessage(e.target.value)} rows={4}
            placeholder="Write in your own words, in English or Hinglish." aria-label="Complaint" />
          <div className="row">
            <span className="chip">{orderId ?? "no order selected"}</span>
            <button disabled={busy || !message.trim() || orders === null}>{busy ? "Checking…" : "Send complaint"}</button>
          </div>
        </form>
        {err && <p className="error">{err}</p>}

        {result && (
          <article className="reply">
            <div className="row"><StatusBadge status={result.status} /><span className="muted">Ticket {result.ticket_id}</span></div>
            <p className="bubble">{result.reply}</p>
            {result.citations && result.citations.length > 0 && <Citations items={result.citations} />}
          </article>
        )}

        <h3>Your tickets</h3>
        {tickets.length === 0 && <p className="muted">No tickets yet.</p>}
        <ul className="tlist">
          {tickets.map((t) => (
            <li key={t.ticket_id}>
              <StatusBadge status={t.status} />
              <span className="tid">{t.ticket_id}</span>
              <span className="msg">{t.message}</span>
              <span className="muted">{t.order_id ?? ""}</span>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}

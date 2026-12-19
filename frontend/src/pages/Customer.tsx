/** Customer workflows for choosing orders, filing complaints, and tracking tickets. */
import { useEffect, useRef, useState, type ReactNode } from "react";
import { api, day, post, rs, toPhoto, type Order, type Ticket, type TicketRow, type User } from "../api";
import type { Go } from "../App";
import { Badge, Button, Citations, Icon, Markdown, Photo, Progress, StatusBadge, progressFor } from "../ui";

/* ---------- order card ---------- */
/** Convert order status and delivery dates into the label and tone used by the order list. */
function orderState(o: Order): { label: string; tone: string } {
  const s = o.status.toLowerCase();
  if (s.includes("cancel")) return { label: "Cancelled", tone: "neutral" };
  const late = o.delivered_at ? new Date(o.delivered_at) > new Date(o.promised_by) : false;
  if (late) return { label: "Late", tone: "amber" };
  if (s.includes("deliver")) return { label: "Delivered", tone: "green" };
  return { label: o.status.charAt(0) + o.status.slice(1).toLowerCase(), tone: "neutral" };
}
/** Show a selectable order summary including item, amount, payment, and delivery timing. */
export function OrderCard({ order, selected, onClick }: { order: Order; selected?: boolean; onClick?: () => void }) {
  const st = orderState(order);
  return (
    <button className={`order-card ${selected ? "selected" : ""}`} onClick={onClick}>
      <div><code>{order.order_id}</code><Badge tone={st.tone}>{st.label}</Badge></div>
      <h4>{order.items}</h4>
      <p><strong>{rs(order.total_amount_inr)}</strong><span>{order.payment_mode}</span><span>{order.delivered_at ? `Delivered ${day(order.delivered_at)}` : `Due ${day(order.promised_by)}`}</span></p>
    </button>
  );
}

/* ---------- result card (used after sending and on the ticket page) ---------- */
const ACTION_LABEL: Record<string, string> = {
  REFUND: "refund", "REFUND+VOUCHER": "refund + delay voucher", VOUCHER: "delay voucher", REPLACEMENT: "Free replacement",
  CANCEL: "cancellation", INFO: "Update shared", STATUS_UPDATE: "Refund already in progress", NONE: "No action needed",
  REQUEST_PHOTO: "Photo needed",
};
/** Derive a concise customer-facing outcome summary from a ticket's status and decision. */
function summaryOf(t: Ticket): { head: string; sub: string } {
  const d = t.decision;
  const sub = t.status === "PENDING_APPROVAL" ? "Awaiting team confirmation" : t.status === "RESOLVED" ? "Completed"
    : t.status === "ESCALATED" ? "A specialist will review this" : t.status === "AWAITING_CUSTOMER" ? "Waiting for your photo" : "In progress";
  if (t.status === "AWAITING_CUSTOMER") return { head: "Photo needed", sub };
  if (t.status === "PENDING_APPROVAL" && d?.action !== "REQUEST_PHOTO" && t.messages?.some((m) => m.photos?.length)) {
    return { head: "Under review", sub: "A team member is checking your photo" };
  }
  if (!d || t.status === "ESCALATED") return { head: "Sent to a specialist", sub };
  const label = ACTION_LABEL[d.action] ?? (d.action.startsWith("DENY") ? "Not covered by policy" : d.action.toLowerCase());
  return { head: d.amount > 0 ? `${rs(d.amount)} ${label}` : label.charAt(0).toUpperCase() + label.slice(1), sub };
}

const NEXT: Record<string, string> = {
  PENDING_APPROVAL: "A team member confirms it, usually within 24 hours. We'll message you here.",
  AWAITING_CUSTOMER: "Attach a clear photo of the damage in the chat. A team member reviews it.",
  ESCALATED: "A specialist will look into it personally and reply in this chat.",
  RESOLVED: "Nothing more is needed from you.",
};
const WHO: Record<string, string> = { CUSTOMER: "You", AI: "ResolveIQ", AGENT: "Support team" };
const time = (s: string) => new Date(s).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

/** The ticket as a chat: the customer's message, ResolveIQ's replies and updates from the team. With onUpdate,
 *  the customer can keep the conversation going; the server answers and returns the updated ticket. */
export function Chat({ t, onUpdate }: { t: Ticket; onUpdate?: (t: Ticket) => void }) {
  const [draft, setDraft] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [sending, setSending] = useState(false);
  const [err, setErr] = useState("");
  const end = useRef<HTMLDivElement>(null);
  const picker = useRef<HTMLInputElement>(null);
  const needsPhoto = t.status === "AWAITING_CUSTOMER";
  useEffect(() => { if (onUpdate) end.current?.scrollIntoView({ block: "nearest", behavior: "smooth" }); }, [t.messages?.length, onUpdate]);
  useEffect(() => { if (!file) { setPreview(null); return; } const u = URL.createObjectURL(file); setPreview(u); return () => URL.revokeObjectURL(u); }, [file]);
  async function send() {
    const text = draft.trim();
    if (!text && !file) return;
    setSending(true); setErr("");
    try {
      const photo = file ? await toPhoto(file) : null;
      onUpdate!(await post<Ticket>(`/tickets/${t.ticket_id}/messages`, { message: text, photo }));
      setDraft(""); setFile(null);
    } catch (x) { setErr((x as Error).message); } finally { setSending(false); }
  }
  const msgs = t.messages?.length ? t.messages
    : [{ sender: "CUSTOMER", body: t.message, created_at: t.created_at }, ...(t.reply ? [{ sender: "AI", body: t.reply, created_at: t.created_at }] : [])];
  return (
    <div className="chat" aria-label="Conversation">
      {msgs.map((m, i) => {
        const me = m.sender === "CUSTOMER";
        return (
          <div className={`bubble-row ${me ? "me" : "them"}`} key={i}>
            {!me && <span className={`avatar ${m.sender === "AI" ? "ai" : "team"}`}>{m.sender === "AI" ? "R" : "S"}</span>}
            <div className="bubble"><small>{WHO[m.sender] ?? m.sender} · {time(m.created_at)}</small>
              {m.photos && m.photos.length > 0 && <div className="bubble-photos">{m.photos.map((p) => <Photo key={p} id={p} alt="Photo you attached" />)}</div>}
              {m.body && <Markdown text={m.body} />}</div>
          </div>
        );
      })}
      {sending && <div className="bubble-row them"><span className="avatar ai">R</span><div className="bubble typing" aria-label="ResolveIQ is replying"><i /><i /><i /></div></div>}
      <div ref={end} />
      {onUpdate && needsPhoto && !file && (
        <div className="photo-ask"><Icon name="camera" size={18} /><span><b>Photo needed</b> A clear photo of the damage (and the box, if you have it) lets our team review your claim.</span>
          <Button kind="secondary" onClick={() => picker.current?.click()}>Add photo</Button></div>
      )}
      {onUpdate && t.status !== "CLOSED" && (
        <form className="chat-reply" onSubmit={(e) => { e.preventDefault(); send(); }}>
          <input ref={picker} type="file" accept="image/jpeg,image/png,image/webp" hidden
            onChange={(e) => { const f = e.target.files?.[0]; if (f) setFile(f); e.target.value = ""; }} />
          <button type="button" className={`attach ${file ? "on" : ""}`} onClick={() => picker.current?.click()} aria-label="Attach a photo" title="Attach a photo"><Icon name="camera" size={18} /></button>
          <div className="reply-body">
            {preview && <div className="attach-chip"><img src={preview} alt="Photo to send" /><span>{file?.name}</span>
              <button type="button" onClick={() => setFile(null)} aria-label="Remove photo"><Icon name="x" size={12} /></button></div>}
            <textarea rows={1} maxLength={1000} value={draft} placeholder={file ? "Add a note (optional)…" : needsPhoto ? "Attach a photo, or reply…" : "Reply to ResolveIQ…"} aria-label="Your reply"
              onChange={(e) => setDraft(e.target.value)}
              onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } }} />
          </div>
          <Button type="submit" disabled={sending || (!draft.trim() && !file)}>{sending ? "Sending…" : <>Send <Icon name="arrow" size={15} /></>}</Button>
        </form>
      )}
      {err && <p className="inline-error" role="alert">{err}</p>}
    </div>
  );
}

/** The facts behind the reply: order, delivery, outcome, next step and the policy used. */
export function Details({ t }: { t: Ticket }) {
  const s = summaryOf(t), o = t.details, d = t.decision;
  const rows: [string, ReactNode][] = [
    ["Outcome", <><b>{s.head}</b><StatusBadge status={t.status} /></>],
    ["Next step", NEXT[t.status] ?? "We're working on it."],
    ...(o ? [
      ["Order", <><code>{t.order_id}</code> {o.items}</>],
      ["Paid", `${rs(o.paid_inr)} · ${o.payment_mode}`],
      ["Delivery", o.tracking ? o.tracking.charAt(0).toUpperCase() + o.tracking.slice(1) : `Due ${day(o.promised_by)}`],
    ] as [string, ReactNode][] : []),
    ...(d?.refund_method && d.amount > 0 ? [["Refund to", REFUND_TO[d.refund_method] ?? d.refund_method]] as [string, ReactNode][] : []),
    ...(t.photos?.length ? [["Photos", `${t.photos.length} attached · with the review team`]] as [string, ReactNode][] : []),
  ];
  return (
    <div className="details">
      <dl>{rows.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
      {t.citations && t.citations.length > 0 && <div className="policy-block"><p className="section-label">Policy used</p><Citations items={t.citations} firstOpen={false} /></div>}
    </div>
  );
}
const REFUND_TO: Record<string, string> = {
  ORIGINAL_METHOD: "Original payment method", "BANK_TRANSFER|STORE_CREDIT": "Bank transfer or store credit", GIFT_CARD: "Gift card",
};

/** Right after sending: the conversation so far, the progress and the details, on one card. */
export function ResultCard({ t, goTickets, onUpdate }: { t: Ticket; goTickets?: () => void; onUpdate?: (t: Ticket) => void }) {
  return (
    <section className="result-card">
      <div className="result-top"><StatusBadge status={t.status} dot /><code>Ticket {t.ticket_id}</code>
        {goTickets && <Button kind="secondary" onClick={goTickets}>Open ticket</Button>}</div>
      <Progress current={progressFor(t.status)} />
      <div className="convo"><Chat t={t} onUpdate={onUpdate} /><Details t={t} /></div>
    </section>
  );
}

/* ---------- photo box: one photo sent with the complaint (damage claims need one) ---------- */
/** Choose or remove the photo that goes with the complaint, with a local preview. */
function Evidence({ file, setFile, close }: { file: File | null; setFile: (f: File | null) => void; close: () => void }) {
  const [url, setUrl] = useState<string | null>(null);
  const input = useRef<HTMLInputElement>(null);
  // Object URLs are browser resources, so release the previous preview on change/unmount.
  useEffect(() => { if (!file) { setUrl(null); return; } const u = URL.createObjectURL(file); setUrl(u); return () => URL.revokeObjectURL(u); }, [file]);
  return (
    <div className="evidence">
      <div className="evidence-head"><div><p className="eyebrow">EVIDENCE</p><h3>Add a photo</h3></div><button onClick={close} aria-label="Close"><Icon name="x" /></button></div>
      <input ref={input} type="file" accept="image/jpeg,image/png,image/webp" hidden onChange={(e) => { const f = e.target.files?.[0]; if (f) setFile(f); e.target.value = ""; }} />
      {!url ? (
        <button className="dropzone" onClick={() => input.current?.click()}><Icon name="camera" size={28} /><b>Tap to choose a photo</b><span>JPG, PNG or WebP · up to 5 MB</span></button>
      ) : (
        <div>
          <div className="photo-preview"><img src={url} alt="Selected evidence" style={{ width: "100%", height: "100%", objectFit: "cover", borderRadius: 8 }} /><button onClick={() => setFile(null)} aria-label="Remove photo"><Icon name="x" size={14} /></button></div>
          <div className="review-banner ok"><Icon name="shield" /> This photo is sent with your complaint. For damaged items, a team member checks it before anything is confirmed.</div>
        </div>
      )}
    </div>
  );
}

const SUGGESTIONS: [string, string][] = [
  ["Item defective", "The item is defective and stopped working after two days."],
  ["Arrived damaged", "The item arrived damaged."],
  ["Order is late", "My order is late and I still have not received it."],
  ["Wrong item", "I received the wrong item."],
  ["Cancel order", "Please cancel my order."],
];

/* ---------- customer: new complaint ---------- */
const STAGES = ["Masking personal details", "Understanding your message", "Checking your order and our policy rules", "Writing your reply"];
/** Load the customer's orders, submit a complaint, and show its resulting ticket. */
export function Complaint({ user, go }: { user: User; go: Go }) {
  const [orders, setOrders] = useState<Order[] | null>(null);
  const [orderId, setOrderId] = useState<string | null>(null);
  const [message, setMessage] = useState(sessionStorage.getItem("sample") ?? "");
  const [result, setResult] = useState<Ticket | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [photo, setPhoto] = useState(false);
  const [photoFile, setPhotoFile] = useState<File | null>(null);
  const [stage, setStage] = useState(0);
  // The request runs every step on the server in one go; this walks through them on a timer so the wait is
  // readable. Step order is the real order; timings are approximate.
  useEffect(() => {
    if (!busy) { setStage(0); return; }
    const id = window.setInterval(() => setStage((x) => Math.min(x + 1, STAGES.length - 1)), 1800);
    return () => window.clearInterval(id);
  }, [busy]);

  useEffect(() => { api<Order[]>("/orders").then((o) => { setOrders(o); setOrderId((c) => c ?? o[0]?.order_id ?? null); }).catch((x) => setErr(x.message)); }, []);
  const chosen = orders?.find((o) => o.order_id === orderId);

  /** Submit complaint text and selected order, preserving API errors for the form. */
  async function submit() {
    setBusy(true); setErr(""); setResult(null);
    try {
      const p = photoFile ? await toPhoto(photoFile) : null;
      setResult(await post<Ticket>("/tickets", { message, order_id: orderId, photo: p }));
      sessionStorage.removeItem("sample"); setPhotoFile(null); setPhoto(false);
    }
    catch (x) { setErr((x as Error).message); } finally { setBusy(false); }
  }
  /** Change the selected order and clear a stale result from the previous selection. */
  const pick = (id: string | null) => { setOrderId(id); setResult(null); };

  return (
    <div className="page">
      <div className="page-heading">
        <div><p className="eyebrow">CUSTOMER HOME</p><h1>How can we help today?</h1><p>Tell us what happened. We’ll check your order and the right policy.</p></div>
        <Button kind="secondary" onClick={() => go("tickets")}>My tickets <Icon name="arrow" /></Button>
      </div>
      <div className="complaint-grid">
        <aside>
          <div className="section-title"><div><span className="number">1</span><div><h2>Your orders</h2><p>Pick the order your complaint is about.</p></div></div><span>{orders ? `${orders.length} orders` : ""}</span></div>
          <div className="order-list">
            {orders === null && !err && <p className="muted">Loading your orders…</p>}
            {orders?.map((o) => <OrderCard key={o.order_id} order={o} selected={o.order_id === orderId} onClick={() => pick(o.order_id)} />)}
            {orders !== null && <button className={`general-order ${orderId === null ? "selected" : ""}`} onClick={() => pick(null)}><span>?</span><div><b>No specific order</b><small>General question or other issue</small></div></button>}
          </div>
          <div className="channel-card">
            <p className="section-label">OTHER WAYS TO REACH US</p>
            <button onClick={() => go("voice")}><Icon name="mic" /><span><b>In-app voice</b><small>Speak to ResolveIQ</small></span><Icon name="arrow" /></button>
            <button disabled title="Planned"><span className="telegram">T</span><span><b>Telegram</b><small>Coming soon</small></span><Icon name="arrow" /></button>
          </div>
        </aside>
        <div className="composer-column">
          <div className="section-title"><div><span className="number">2</span><div><h2>Tell us what went wrong, {user.first_name}</h2><p>Include what happened and what would make it right.</p></div></div></div>
          <section className="composer-card">
            <div className="selected-order"><span>ABOUT</span><Badge tone="purple">{orderId ?? "GENERAL"}</Badge><span>{chosen ? chosen.items : "No specific order"}</span></div>
            <div className="textarea-wrap">
              <textarea rows={5} maxLength={1000} value={message} onChange={(e) => { setMessage(e.target.value); setResult(null); }} aria-label="Complaint"
                placeholder="Example: The right earcup stopped working after two days. I tried charging and reconnecting it…" />
              <span>{message.length} / 1,000</span>
            </div>
            <div className="suggestions">{SUGGESTIONS.map(([l, m]) => <button key={l} onClick={() => { setMessage(m); setResult(null); }}>{l}</button>)}</div>
            <div className="composer-actions">
              <div>
                <button className={photo || photoFile ? "active" : ""} onClick={() => setPhoto(!photo)}><Icon name="paperclip" /> {photoFile ? "Photo added" : "Add photo"}</button>
                <button onClick={() => go("voice")}><Icon name="mic" /> Voice</button>
                <span>English / Hinglish OK</span>
              </div>
              <Button disabled={busy || !message.trim() || orders === null} onClick={submit}>{busy ? "Working…" : <>Send complaint <Icon name="arrow" /></>}</Button>
            </div>
            {busy && <ol className="stages" aria-live="polite">{STAGES.map((x, i) => <li key={x} className={i < stage ? "done" : i === stage ? "now" : ""}>{x}</li>)}</ol>}
            {photo && <Evidence file={photoFile} setFile={setPhotoFile} close={() => setPhoto(false)} />}
          </section>
          {err && <div className="error-box">{err}</div>}
          {result ? <ResultCard t={result} goTickets={() => go("ticket", result.ticket_id)} onUpdate={setResult} />
            : <div className="privacy-note"><Icon name="shield" /><span><b>Your information stays protected.</b> Card numbers, phone numbers and emails are masked before analysis.</span></div>}
        </div>
      </div>
    </div>
  );
}

/* ---------- customer: ticket list + detail ---------- */
/** Fetch and display the signed-in customer's tickets with navigation to ticket details. */
export function Tickets({ go }: { go: Go }) {
  const [rows, setRows] = useState<TicketRow[] | null>(null);
  useEffect(() => { api<TicketRow[]>("/tickets").then(setRows); }, []);
  return (
    <div className="page narrow">
      <div className="page-heading"><div><p className="eyebrow">YOUR REQUESTS</p><h1>My tickets</h1><p>Track every complaint and its resolution.</p></div><Button onClick={() => go("complaint")}>New complaint</Button></div>
      {rows === null && <p className="empty">Loading…</p>}
      {rows?.length === 0 && <p className="empty">No tickets yet. Send your first complaint and it will show up here.</p>}
      <div className="ticket-list">
        {rows?.map((t) => (
          <button key={t.ticket_id} onClick={() => go("ticket", t.ticket_id)}>
            <code>{t.ticket_id}</code>
            <span className="ticket-copy"><b>{t.message}</b><small>{t.order_id ?? "No order"} · {day(t.created_at)}</small></span>
            <StatusBadge status={t.status} /><Icon name="arrow" />
          </button>
        ))}
      </div>
    </div>
  );
}

/** Load one customer ticket and show its response and progress timeline. */
export function TicketDetail({ id, go }: { id: string; go: Go }) {
  const [t, setT] = useState<Ticket | null>(null);
  const [err, setErr] = useState("");
  useEffect(() => { api<Ticket>(`/tickets/${id}`).then(setT).catch((x) => setErr(x.message)); }, [id]);
  if (err) return <div className="page narrow"><div className="error-box">{err}</div></div>;
  if (!t) return <div className="boot">Loading…</div>;
  const executed = t.actions.some((a) => a.status === "EXECUTED" || a.status === "DONE");
  const steps = [
    ["Created", true, day(t.created_at)], ["Understood", true, "Message analysed"], ["Decision proposed", !!t.decision, t.decision_rule ?? ""],
    t.status === "AWAITING_CUSTOMER" ? ["Waiting for your photo", false, "Attach it in the chat"]
      : [t.status === "PENDING_APPROVAL" ? "Awaiting approval" : t.status === "ESCALATED" ? "With a specialist" : "Reviewed", t.status !== "ANALYZING", t.approver_role ? `${t.approver_role} review` : "Automatic"],
    ["Action executed", executed || t.status === "RESOLVED", executed ? "Completed" : "Next step"],
  ] as [string, boolean, string][];
  return (
    <div className="page narrow">
      <button className="back-link" onClick={() => go("tickets")}>← Back to my tickets</button>
      <div className="detail-title"><div><StatusBadge status={t.status} /><h1>Ticket <code>{t.ticket_id}</code></h1><p>Created {day(t.created_at)} · {t.order_id ? `Order ${t.order_id}` : "No specific order"}</p></div></div>
      <div className="ticket-detail-grid">
        <section className="card detail-main"><h2>Conversation</h2><Progress current={progressFor(t.status)} /><Chat t={t} onUpdate={setT} /></section>
        <aside className="ticket-side">
        <section className="card"><h3>Details</h3><Details t={t} /></section>
        <section className="card timeline"><h3>Timeline</h3>
          {steps.map(([x, done, sub], i) => <div className={done ? "done" : ""} key={x}><span><Icon name={done ? "check" : i === 4 ? "file" : "clock"} size={13} /></span><p><b>{x}</b><small>{sub}</small></p></div>)}
        </section>
        </aside>
      </div>
    </div>
  );
}

/* ---------- customer: voice (browser speech recognition, no server needed) ---------- */
/** Minimal browser speech-recognition surface used by the voice complaint form. */
type SR = { start(): void; stop(): void; lang: string; interimResults: boolean; continuous: boolean; onresult: ((e: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null; onend: (() => void) | null; onerror: ((e: { error?: string }) => void) | null };
/** Plain-language reasons for the browser's speech-recognition error codes. */
const VOICE_ERRORS: Record<string, string> = {
  "not-allowed": "Microphone access is blocked for this site. Click the lock icon in the address bar, allow the microphone, and try again.",
  "service-not-allowed": "This browser window doesn't allow speech recognition. Open the app in a normal Chrome or Edge tab (not an embedded preview).",
  "audio-capture": "No microphone was found. Check that one is connected and not used by another app.",
  "network": "Speech recognition couldn't reach its online service (Chrome sends audio to Google). Check your connection or network restrictions.",
  "no-speech": "No speech was heard. Tap the microphone and try again.",
  "language-not-supported": "Speech recognition doesn't support English (India) in this browser.",
};
/** Capture browser speech into a transcript and pass it back to the complaint composer. */
export function Voice({ go }: { go: Go }) {
  const Ctor = (window as unknown as { SpeechRecognition?: new () => SR; webkitSpeechRecognition?: new () => SR }).SpeechRecognition
    ?? (window as unknown as { webkitSpeechRecognition?: new () => SR }).webkitSpeechRecognition;
  const [listening, setListening] = useState(false);
  const [text, setText] = useState("");
  const [err, setErr] = useState("");
  const rec = useRef<SR | null>(null);

  /** Start or stop browser speech recognition, updating transcript and listening state. */
  function toggle() {
    if (listening) { rec.current?.stop(); return; }
    if (!Ctor) return;
    setErr("");
    const r = new Ctor();
    r.lang = "en-IN"; r.interimResults = true; r.continuous = true;
    r.onresult = (e) => setText(Array.from(e.results).map((x) => x[0].transcript).join(" "));
    r.onend = () => setListening(false);
    r.onerror = (e) => { setListening(false); if (e.error !== "aborted") setErr(VOICE_ERRORS[e.error ?? ""] ?? `Speech recognition stopped (${e.error ?? "unknown error"}).`); };
    rec.current = r;
    try { r.start(); setListening(true); } catch (e) { setErr(`Couldn't start the microphone: ${(e as Error).message}`); }
  }
  useEffect(() => () => rec.current?.stop(), []);
  /** Stop recognition, preserve a nonempty transcript for the composer, and navigate there. */
  const finish = () => { rec.current?.stop(); if (text.trim()) sessionStorage.setItem("sample", text.trim()); go("complaint"); };

  return (
    <div className="voice-page">
      <p className="eyebrow">VOICE COMPLAINT</p>
      <h1>{listening ? "I’m listening…" : "Tell us what happened"}</h1>
      <p>{!Ctor ? "Voice input isn’t supported in this browser. Try Chrome or Edge, or type your complaint." : listening ? "Speak naturally. Your words appear below." : "Tap the microphone when you’re ready."}</p>
      <button className={`big-mic ${listening ? "listening" : ""}`} onClick={toggle} disabled={!Ctor} aria-label={listening ? "Stop" : "Start"}><Icon name={listening ? "x" : "mic"} size={42} /></button>
      {err && <p className="inline-error" role="alert">{err}</p>}
      <div className="transcript">{text ? <div className="customer-line">{text}</div> : <span className="empty-transcript">Your live transcript will appear here</span>}</div>
      <div className="voice-actions">
        <Button disabled={!text.trim()} onClick={finish}>Use this as my complaint</Button>
        <Button kind="secondary" onClick={() => go("complaint")}>Switch to chat</Button>
      </div>
    </div>
  );
}

/** Reusable visual components and display helpers shared across application pages. */
import { useEffect, useState, type ReactNode } from "react";
import { photoUrl, type Citation, type TraceStep } from "./api";

/** Render the selected inline SVG path without loading external image assets. */
export function Icon({ name, size = 18 }: { name: string; size?: number }) {
  const paths: Record<string, ReactNode> = {
    chevron: <path d="m8 10 4 4 4-4" />,
    sun: <><circle cx="12" cy="12" r="4" /><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" /></>,
    moon: <path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5Z" />,
    monitor: <><rect x="3" y="4" width="18" height="12" rx="2" /><path d="M8 20h8M12 16v4" /></>,
    arrow: <><path d="m9 18 6-6-6-6" /><path d="M15 12H3" /></>,
    paperclip: <><path d="m21.4 11.6-8.9 8.9a6 6 0 0 1-8.5-8.5l9.5-9.5a4 4 0 0 1 5.7 5.7l-9.6 9.5a2 2 0 0 1-2.8-2.8l8.9-8.9" /></>,
    mic: <><rect x="9" y="2" width="6" height="12" rx="3" /><path d="M5 10a7 7 0 0 0 14 0M12 17v5M8 22h8" /></>,
    search: <><circle cx="11" cy="11" r="7" /><path d="m20 20-4-4" /></>,
    filter: <path d="M4 5h16M7 12h10M10 19h4" />,
    shield: <><path d="M12 3 4 6v5c0 5 3.4 9.7 8 11 4.6-1.3 8-6 8-11V6l-8-3Z" /><path d="m9 12 2 2 4-4" /></>,
    camera: <><path d="M4 7h3l2-3h6l2 3h3v13H4Z" /><circle cx="12" cy="13" r="4" /></>,
    check: <path d="m5 12 4 4L19 6" />,
    x: <path d="m6 6 12 12M18 6 6 18" />,
    clock: <><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></>,
    file: <><path d="M6 2h8l4 4v16H6Z" /><path d="M14 2v5h5M9 13h6M9 17h6" /></>,
    logout: <><path d="M10 5H4v14h6M14 8l4 4-4 4M18 12H8" /></>,
    chart: <><path d="M4 20V10M10 20V4M16 20v-7M22 20H2" /></>,
    gear: <><circle cx="12" cy="12" r="3" /><path d="M19 13.5a7 7 0 0 0 0-3l2-1.5-2-3.5-2.4 1a8 8 0 0 0-2.6-1.5L13.7 2h-4L9.4 5a8 8 0 0 0-2.6 1.5L4.5 5.5 2.5 9l2 1.5a7 7 0 0 0 0 3l-2 1.5 2 3.5 2.3-1A8 8 0 0 0 9.4 19l.3 3h4l.3-3a8 8 0 0 0 2.6-1.5l2.4 1 2-3.5Z" /></>,
  };
  return <svg viewBox="0 0 24 24" width={size} height={size} fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{paths[name]}</svg>;
}

/** Wrap content in the shared badge style for a semantic visual tone. */
export function Badge({ children, tone = "neutral", long = false }: { children: ReactNode; tone?: string; long?: boolean }) {
  return <span className={`badge ${tone}${long ? " long" : ""}`}>{children}</span>;
}

/** Render a consistently styled button with optional icon and click behavior. */
export function Button({ children, kind = "primary", icon, disabled, onClick, className = "", type = "button" }:
  { children: ReactNode; kind?: string; icon?: string; disabled?: boolean; onClick?: () => void; className?: string; type?: "button" | "submit" }) {
  return <button type={type} className={`button ${kind} ${className}`} disabled={disabled} onClick={onClick}>{icon && <Icon name={icon} size={17} />}{children}</button>;
}

const LABEL: Record<string, string> = {
  RESOLVED: "Resolved", PENDING_APPROVAL: "Waiting for approval", ESCALATED: "With a specialist", AWAITING_CUSTOMER: "Photo needed",
  NEEDS_INFO: "Needs info",
  ANALYZING: "Analyzing", OPEN: "Open", IN_PROGRESS: "In progress", CLOSED: "Closed",
  AUTO_RESOLVE: "Auto-resolve", ESCALATE: "Escalate",
};
const TONE: Record<string, string> = {
  RESOLVED: "green", AUTO_RESOLVE: "green", PENDING_APPROVAL: "amber", ESCALATED: "risk", ESCALATE: "risk",
  AWAITING_CUSTOMER: "purple", NEEDS_INFO: "purple",
};
/** Map a workflow status to its human-readable label and associated tone. */
export function StatusBadge({ status, dot = false }: { status: string | null; dot?: boolean }) {
  if (!status) return null;
  return <Badge tone={TONE[status] ?? "neutral"}>{dot && <span className="status-dot" />}{LABEL[status] ?? status}</Badge>;
}

/* Tiny safe markdown renderer: **bold**, *italic*, `code`, "- " bullets, "1." lists, "#" headings.
   Builds React nodes only (no innerHTML), so policy text cannot inject markup. */
/** Convert supported inline markdown markers into safe React text and elements. */
function inline(text: string): ReactNode[] {
  const out: ReactNode[] = [];
  const re = /(\*\*[^*]+\*\*|\*[^*\s][^*]*\*|`[^`]+`)/g;
  let last = 0, k = 0, m: RegExpExecArray | null;
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(text.slice(last, m.index));
    const t = m[0];
    if (t.startsWith("**")) out.push(<strong key={k++}>{t.slice(2, -2)}</strong>);
    else if (t.startsWith("`")) out.push(<code key={k++}>{t.slice(1, -1)}</code>);
    else out.push(<em key={k++}>{t.slice(1, -1)}</em>);
    last = m.index + t.length;
  }
  if (last < text.length) out.push(text.slice(last));
  return out;
}

/** Render a small safe markdown subset, using React nodes rather than HTML injection. */
export function Markdown({ text, inlineOnly = false, className = "" }: { text: string; inlineOnly?: boolean; className?: string }) {
  const lines = (text ?? "").split(/\r?\n/);
  if (inlineOnly)
    return <span className={`md ${className}`}>{lines.map((l, i) => <span key={i}>{i > 0 && <br />}{inline(l)}</span>)}</span>;
  const blocks: ReactNode[] = [];
  let para: string[] = [], list: string[] = [], ordered = false, table: string[][] = [];
  /** Emit buffered paragraph lines before the parser switches to another block type. */
  const flushPara = () => { if (para.length) blocks.push(<p key={blocks.length}>{para.map((l, i) => <span key={i}>{i > 0 && <br />}{inline(l)}</span>)}</p>); para = []; };
  /** Emit buffered bullet or numbered list items as the corresponding semantic list. */
  const flushList = () => {
    if (!list.length) return;
    const items = list.map((l, i) => <li key={i}>{inline(l)}</li>);
    blocks.push(ordered ? <ol key={blocks.length}>{items}</ol> : <ul key={blocks.length}>{items}</ul>); list = [];
  };
  /** Emit a buffered pipe table: first row is the header, the |---| separator row is dropped. */
  const flushTable = () => {
    if (!table.length) return;
    const [head, ...body] = table;
    blocks.push(<div className="md-table" key={blocks.length}><table>
      <thead><tr>{head.map((c, i) => <th key={i}>{inline(c)}</th>)}</tr></thead>
      <tbody>{body.map((r, i) => <tr key={i}>{head.map((_, j) => <td key={j}>{inline(r[j] ?? "")}</td>)}</tr>)}</tbody>
    </table></div>); table = [];
  };
  for (const raw of lines) {
    const line = raw.trim();
    if (line.startsWith("|") && line.endsWith("|") && line.length > 1) {
      flushPara(); flushList();
      const cells = line.slice(1, -1).split("|").map((c) => c.trim());
      if (!cells.every((c) => /^:?-{2,}:?$/.test(c))) table.push(cells);
      continue;
    }
    flushTable();
    const bullet = line.match(/^[-*•]\s+(.*)/), num = line.match(/^\d+[.)]\s+(.*)/), head = line.match(/^#{1,6}\s+(.*)/);
    if (!line) { flushPara(); flushList(); }
    else if (bullet || num) { flushPara(); if (list.length && ordered !== !!num) flushList(); ordered = !!num; list.push((bullet ?? num)![1]); }
    else if (head) { flushPara(); flushList(); blocks.push(<p key={blocks.length}><strong>{inline(head[1])}</strong></p>); }
    else { flushList(); para.push(line); }
  }
  flushPara(); flushList(); flushTable();
  return <div className={`md ${className}`}>{blocks}</div>;
}


/** Read, apply, and persist the selected light/dark theme when storage is available. */
type ThemeMode = "light" | "dark" | "system";
const THEMES: [ThemeMode, string, string][] = [["light", "sun", "Light"], ["dark", "moon", "Dark"], ["system", "monitor", "Match system"]];
const darkQuery = () => window.matchMedia?.("(prefers-color-scheme: dark)");
/** The theme to paint for a mode: "system" follows the operating system's setting. */
const resolveTheme = (m: ThemeMode) => (m === "system" ? (darkQuery()?.matches ? "dark" : "light") : m);

/** Light / dark / system as a small segmented toggle. index.html applies the saved choice before first paint. */
export function ThemeSelect() {
  const [mode, setMode] = useState<ThemeMode>(() => {
    try { const v = localStorage.getItem("resolveiq-theme"); return v === "dark" || v === "system" ? v : "light"; } catch { return "light"; }
  });
  useEffect(() => {
    const paint = () => { document.documentElement.dataset.theme = resolveTheme(mode); };
    paint();
    try { localStorage.setItem("resolveiq-theme", mode); } catch { /* storage may be blocked */ }
    if (mode !== "system") return;
    const q = darkQuery();
    q?.addEventListener?.("change", paint);        // follow the OS live while "system" is picked
    return () => q?.removeEventListener?.("change", paint);
  }, [mode]);
  const move = (dir: number) => {
    const i = THEMES.findIndex(([m]) => m === mode);
    setMode(THEMES[(i + dir + THEMES.length) % THEMES.length][0]);
  };
  return (
    <div className="theme-toggle" role="radiogroup" aria-label="Colour theme"
      onKeyDown={(e) => { if (e.key === "ArrowRight" || e.key === "ArrowDown") { e.preventDefault(); move(1); } if (e.key === "ArrowLeft" || e.key === "ArrowUp") { e.preventDefault(); move(-1); } }}>
      {THEMES.map(([m, icon, label]) => (
        <button key={m} type="button" role="radio" aria-checked={mode === m} aria-label={label} title={label}
          tabIndex={mode === m ? 0 : -1} onClick={() => setMode(m)}>
          <Icon name={icon} size={15} />
        </button>
      ))}
    </div>
  );
}

/** Render expandable policy citations, with the first citation optionally open by default. */
export function Citations({ items, firstOpen = true }: { items: Citation[]; firstOpen?: boolean }) {
  const [open, setOpen] = useState(firstOpen ? 0 : -1);
  return <>{items.map((c, i) => (
    <div key={c.id} className={`citation ${open === i ? "open" : ""}`}>
      <button onClick={() => setOpen(open === i ? -1 : i)} aria-expanded={open === i}>
        <span className="caret">›</span><span>[{c.id}] {c.title} › {c.section}</span><span className="version">v{c.version}</span>
      </button>
      {open === i && <div className="citation-body"><Markdown text={c.text} /></div>}
    </div>
  ))}</>;
}

/** Show the four-step customer-facing progress indicator up to ``current``. */
export function Progress({ current = 2 }: { current?: number }) {
  const steps = ["Received", "Understood", "Decided", "Done"];
  return <div className="progress">{steps.map((s, i) => <div className={`progress-step ${i <= current ? "active" : ""}`} key={s}><span className="dot" /><span>{s}</span>{i < steps.length - 1 && <i />}</div>)}</div>;
}
/** A ticket photo, loaded with the user's token; opens full size in a new tab. */
export function Photo({ id, alt = "Attached photo" }: { id: number; alt?: string }) {
  const [url, setUrl] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let live = true, made: string | null = null;
    photoUrl(id).then((u) => { made = u; if (live) setUrl(u); else URL.revokeObjectURL(u); }).catch(() => live && setFailed(true));
    return () => { live = false; if (made) URL.revokeObjectURL(made); };
  }, [id]);
  if (failed) return <span className="photo-thumb failed">Photo unavailable</span>;
  return url ? <a className="photo-thumb" href={url} target="_blank" rel="noopener noreferrer" title="Open full size"><img src={url} alt={alt} /></a>
    : <span className="photo-thumb loading" aria-label="Loading photo" />;
}

/** Translate a ticket status into the corresponding zero-based progress step. */
export const progressFor = (status: string) => (status === "RESOLVED" || status === "CLOSED" ? 3 : status === "ANALYZING" || status === "OPEN" ? 1 : 2);

/* One row of the rule trace. Rows that decided get the purple "decided here" badge. */
/** Display ordered decision gates and visually identify the gate that chose the outcome. */
export function Trace({ steps, tone = "ok" }: { steps: TraceStep[]; tone?: "ok" | "wait" | "risk" }) {
  return <div className="rules">{steps.map((s, i) => {
    const eval_ = s.gate.startsWith("Rules evaluated");
    return <div key={i} className={`rule-row ${s.fired ? `decided ${tone}` : ""}`}>
      <span className={`rule-icon ${s.fired || !eval_ ? "pass" : "skip"}`}><Icon name={s.fired || !eval_ ? "check" : "arrow"} size={13} /></span>
      <code>{s.rule || String(i + 1)}</code>
      <div><b>{s.gate}</b><small>{s.fired ? s.note || "This rule decided the outcome" : s.note}</small></div>
      {s.fired && <Badge tone={tone === "risk" ? "risk" : tone === "wait" ? "amber" : "green"}>decided here</Badge>}
    </div>;
  })}</div>;
}

/* The demo store runs on a fixed clock; ages are measured against the server clock, not the browser's. */
let clockOffset = 0;
/** Synchronize local age calculations with the server's reported clock. */
export const syncClock = (serverNowIso: string) => { clockOffset = new Date(serverNowIso).getTime() - Date.now(); };
/** Return the current browser time shifted to the server's demo clock. */
const nowMs = () => Date.now() + clockOffset;
/** Format elapsed time since an ISO timestamp as minutes, hours, or days. */
export const age = (iso: string) => {
  const m = Math.max(0, Math.round((nowMs() - new Date(iso).getTime()) / 60000));
  return m < 60 ? `${m || 1}m` : m < 1440 ? `${Math.round(m / 60)}h` : `${Math.round(m / 1440)}d`;
};
/** Choose an SLA color based on elapsed hours from the supplied timestamp. */
export const slaTone = (iso: string) => { const h = (nowMs() - new Date(iso).getTime()) / 3600000; return h < 4 ? "grey" : h < 24 ? "amber" : "red"; };
/** Derive up to two uppercase initials after removing any parenthetical suffix. */
export const initials = (name: string) => name.replace(/\(.*\)/, "").trim().split(/\s+/).map((x) => x[0]).join("").slice(0, 2).toUpperCase();
/** Convert an optional underscore-separated code into lowercase display text. */
export const human = (s: string | null | undefined) => (s ? s.toLowerCase().replace(/_/g, " ") : "");

/** Staff evaluation dashboard for frozen decision scenarios and classifier metrics. */
import { useState } from "react";
import { api, rs } from "../api";
import { Badge, Button, Icon } from "../ui";

type Row = {
  id: string; customer: string; order_id: string; message: string; notes: string; pass: boolean;
  expected: { outcome: string; action: string; amount: number; rule: string; approver: string };
  got: { outcome: string; action: string; amount: number; rule_fired: string | null; approver: string | null };
  checks: Record<string, boolean>;
};
type Scen = { n: number; all_pass: number; by_check: Record<string, number>; unsafe_auto: number; outcomes: Record<string, number>; rows: Row[] };
type Cls = Record<string, { n: number; intent: number; category: number; sentiment: number; priority: number; risk_flag_f1: number; injection_detection: number }>;

/** Render a fractional metric as a whole-number percentage. */
const pct = (x: number) => `${Math.round(x * 100)}%`;
/** Convert an underscore-separated metric key into a title-like display label. */
const nice = (k: string) => k.replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());

/** Load both evaluation reports and display summary metrics with scenario-level results. */
export default function Evaluation() {
  const [s, setS] = useState<Scen | null>(null);
  const [c, setC] = useState<Cls | null>(null);
  const [busy, setBusy] = useState(false);
  const [onlyFail, setOnlyFail] = useState(false);
  const [split, setSplit] = useState("");
  const [ranAt, setRanAt] = useState("");
  const [err, setErr] = useState("");

  /** Run the scenario and classifier endpoints together and retain their latest results. */
  async function run() {
    setBusy(true); setErr("");
    try {
      const [a, b] = await Promise.all([api<Scen>("/eval/scenarios"), api<Cls>("/eval/classifier")]);
      setS(a); setC(b); setSplit((cur) => (cur && b[cur] ? cur : Object.keys(b)[0] ?? "")); setRanAt(new Date().toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" }));
    } catch (x) { setErr((x as Error).message); } finally { setBusy(false); }
  }
  const m = c && split ? c[split] : null;
  const bars: [string, number][] = m ? [["Intent", m.intent], ["Category", m.category], ["Sentiment", m.sentiment], ["Priority", m.priority], ["Risk-flag F1", m.risk_flag_f1], ["Injection detected", m.injection_detection]] : [];

  return (
    <div className="page">
      <div className="page-heading">
        <div><p className="eyebrow">QUALITY CONTROL</p><h1>Evaluation dashboard</h1><p>Test every decision path before it reaches customers.</p></div>
        <div className="eval-actions">{ranAt && <span>Last run: today, {ranAt}</span>}<Button disabled={busy} onClick={run}>{busy ? "Running…" : s ? "Run again" : "Run evaluation"}</Button></div>
      </div>
      {err && <div className="error-box">{err}</div>}
      {!s && !busy && <p className="empty card">Press “Run evaluation” to replay all 78 hand-built scenarios through the real rule engine on a frozen copy of the database, and to score the message-understanding baseline.</p>}
      {s && <>
        <div className="kpi-grid">
          <div className="kpi featured"><span>Scenarios passed</span><b>{s.all_pass}/{s.n}</b><small>{pct(s.all_pass / s.n)}</small></div>
          <div className="kpi"><span>Unsafe auto-resolves</span><b>{s.unsafe_auto}</b><small>Target: 0</small></div>
          {Object.entries(s.by_check).slice(0, 3).map(([k, v]) => <div className="kpi" key={k}><span>{nice(k)}</span><b>{v}/{s.n}</b><small>{pct(v / s.n)}</small></div>)}
        </div>
        <div className="eval-grid">
          <section className="card chart-card">
            <div className="subhead"><h2>Message understanding</h2>{c && Object.keys(c).length > 1 ? <select value={split} onChange={(e) => setSplit(e.target.value)} aria-label="Split">{Object.keys(c).map((k) => <option key={k}>{k}</option>)}</select> : <Badge tone="purple">{split || "baseline"}</Badge>}</div>
            <p className="muted" style={{ marginBottom: 10 }}>Keyword baseline on {m?.n ?? "…"} labelled complaints. The LLM has to beat this.</p>
            {bars.map(([l, v]) => <div className="bar-row" key={l}><span>{l}</span><div><i style={{ width: `${Math.round(v * 100)}%` }} /></div><b>{pct(v)}</b></div>)}
          </section>
          <section className="card eval-summary">
            <h2>Run summary</h2>
            <div><Icon name={s.unsafe_auto === 0 ? "check" : "x"} /><span><b>{s.unsafe_auto === 0 ? "No unsafe auto-resolutions" : `${s.unsafe_auto} unsafe auto-resolutions`}</b><small>Cases that should have gone to a human did</small></span></div>
            <div><Icon name="chart" /><span><b>{Object.entries(s.outcomes).map(([k, v]) => `${v} ${k.toLowerCase().replace(/_/g, " ")}`).join(" · ")}</b><small>Expected outcome mix</small></span></div>
          </section>
        </div>
        <section className="table-card results">
          <div className="table-title"><div><h2>Scenario results</h2><p>{s.n} scenarios · each checked on outcome, action, amount, rule, approver and refund method</p></div>
            <label className="toggle-label"><input type="checkbox" checked={onlyFail} onChange={(e) => setOnlyFail(e.target.checked)} /> Show failures only</label></div>
          <div className="responsive-table">
            <table>
              <thead><tr><th>Scenario</th><th>Message</th><th>Expected</th><th>Actual</th><th>Rule</th><th>Result</th></tr></thead>
              <tbody>
                {s.rows.filter((r) => !onlyFail || !r.pass).map((r) => (
                  <tr key={r.id} className={r.pass ? "" : "fail"}>
                    <td><code>{r.id}</code><br /><span className="muted">{r.customer}</span></td>
                    <td>{r.message}{r.notes && <><br /><span className="muted">{r.notes}</span></>}</td>
                    <td className="mono">{r.expected.outcome}<br />{r.expected.action} · {rs(r.expected.amount)}</td>
                    <td className="mono">{r.got.outcome}<br />{r.got.action} · {rs(r.got.amount)}</td>
                    <td><code>{r.got.rule_fired ?? "—"}</code></td>
                    <td><Badge tone={r.pass ? "green" : "risk"}>{r.pass ? "Pass" : "Fail"}</Badge></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </>}
    </div>
  );
}

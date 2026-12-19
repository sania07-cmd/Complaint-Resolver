/** Staff evaluation dashboard for frozen decision scenarios and classifier metrics. */
import { useEffect, useState } from "react";
import { api, llmLabel, post, rs, type LlmInfo } from "../api";
import { Badge, Button, Icon } from "../ui";

type Row = {
  id: string; customer: string; order_id: string; message: string; notes: string; pass: boolean;
  expected: { outcome: string; action: string; amount: number; rule: string; approver: string };
  got: { outcome: string; action: string; amount: number; rule_fired: string | null; approver: string | null };
  checks: Record<string, boolean>;
};
type Scen = { n: number; all_pass: number; by_check: Record<string, number>; unsafe_auto: number; outcomes: Record<string, number>; rows: Row[] };
type Split = { n: number; intent: number; category: number; sentiment: number; priority: number; risk_flag_f1: number | null; injection_detection: number; llm_fallbacks?: number };
type Scores = { validation: Split; test: Split };
type LlmRun = { running: boolean; done: number; total: number; failed: number; last_error: string; error: string | null; cancel?: boolean };
type Cls = { baseline: Scores; llm: (Scores & { model: string; ran_at: string; limit: number | null }) | null; llm_run: LlmRun; llm_config: LlmInfo };
const METRICS: [keyof Split, string][] = [["intent", "Intent"], ["category", "Category"], ["sentiment", "Sentiment"], ["priority", "Priority"], ["risk_flag_f1", "Risk-flag F1"], ["injection_detection", "Injection detected"]];

/** Render a fractional metric as a whole-number percentage. */
const pct = (x: number | null | undefined) => (x == null ? "n/a" : `${Math.round(x * 100)}%`);
/** Convert an underscore-separated metric key into a title-like display label. */
const nice = (k: string) => k.replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());

/** Load both evaluation reports and display summary metrics with scenario-level results. */
export default function Evaluation() {
  const [s, setS] = useState<Scen | null>(null);
  const [c, setC] = useState<Cls | null>(null);
  const [busy, setBusy] = useState(false);
  const [onlyFail, setOnlyFail] = useState(false);
  const [split, setSplit] = useState<"validation" | "test">("test");
  const [ranAt, setRanAt] = useState("");
  const [err, setErr] = useState("");

  /** Run the scenario and classifier endpoints together and retain their latest results. */
  async function run() {
    setBusy(true); setErr("");
    try {
      const [a, b] = await Promise.all([api<Scen>("/eval/scenarios"), api<Cls>("/eval/classifier")]);
      setS(a); setC(b); setRanAt(new Date().toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" }));
    } catch (x) { setErr((x as Error).message); } finally { setBusy(false); }
  }
  const base = c?.baseline[split];
  const llm = c?.llm?.[split];
  const running = c?.llm_run.running ?? false;
  // While an LLM run is going, poll for progress and pick up the result when it lands.
  useEffect(() => {
    if (!running) return;
    const id = window.setInterval(() => api<Cls>("/eval/classifier").then(setC).catch(() => {}), 2500);
    return () => window.clearInterval(id);
  }, [running]);
  async function stopLlm() {
    setErr("");
    try { await post("/eval/classifier/llm/stop"); setC(await api<Cls>("/eval/classifier")); }
    catch (x) { setErr((x as Error).message); }
  }
  async function runLlm(limit: number | null) {
    setErr("");
    try { await post("/eval/classifier/llm", { limit }); setC(await api<Cls>("/eval/classifier")); }
    catch (x) { setErr((x as Error).message); }
  }

  return (
    <div className="page">
      <div className="page-heading">
        <div><p className="eyebrow">QUALITY CONTROL</p><h1>Evaluation dashboard</h1><p>Test every decision path before it reaches customers.</p></div>
        <div className="eval-actions">{ranAt && <span>Last run: today, {ranAt}</span>}<Button disabled={busy} onClick={run}>{busy ? "Running…" : s ? "Run again" : "Run evaluation"}</Button></div>
      </div>
      {err && <div className="error-box">{err}</div>}
      {!s && !busy && <p className="empty card">Press “Run evaluation” to replay all 78 hand-built scenarios through the real rule engine on a frozen copy of the database, and to score message understanding (keyword baseline, and the LLM if you run it).</p>}
      {s && <>
        <div className="kpi-grid">
          <div className="kpi featured"><span>Scenarios passed</span><b>{s.all_pass}/{s.n}</b><small>{pct(s.all_pass / s.n)}</small></div>
          <div className="kpi"><span>Unsafe auto-resolves</span><b>{s.unsafe_auto}</b><small>Target: 0</small></div>
          {Object.entries(s.by_check).slice(0, 3).map(([k, v]) => <div className="kpi" key={k}><span>{nice(k)}</span><b>{v}/{s.n}</b><small>{pct(v / s.n)}</small></div>)}
        </div>
        <div className="eval-grid">
          <section className="card chart-card">
            <div className="subhead"><h2>Message understanding</h2>
              <select value={split} onChange={(e) => setSplit(e.target.value as "validation" | "test")} aria-label="Split"><option value="test">test</option><option value="validation">validation</option></select></div>
            <div className="legend" style={{ margin: "6px 0 4px" }}><span>Keyword baseline · {base?.n ?? "…"} messages</span>{llm && <span className="llm">{c!.llm!.model} · {llm.n} messages</span>}</div>
            {METRICS.map(([k, l]) => (
              <div className="bar-pair" key={k}><span>{l}</span><div>
                <div className="bar"><div className="track"><i style={{ width: `${Math.round(((base?.[k] as number | null) ?? 0) * 100)}%` }} /></div><b>{pct(base?.[k] as number | null)}</b></div>
                {llm && <div className="bar llm"><div className="track"><i style={{ width: `${Math.round(((llm[k] as number | null) ?? 0) * 100)}%` }} /></div><b>{pct(llm[k] as number | null)}</b></div>}
              </div></div>))}
            <div className="run-llm">
              {running ? <><span>Scoring the LLM… {c!.llm_run.done}/{c!.llm_run.total || "…"}{c!.llm_run.failed ? ` · ${c!.llm_run.failed} fell back` : ""}{c!.llm_run.cancel ? " · stopping after this message…" : ""}</span>
                {!c!.llm_run.cancel && <Button kind="secondary" onClick={stopLlm}>Stop</Button>}</> : <>
                <Button kind="secondary" disabled={!c?.llm_config.configured} onClick={() => runLlm(30)}>Score LLM · quick (30 + 30)</Button>
                <Button kind="secondary" disabled={!c?.llm_config.configured} onClick={() => runLlm(null)}>Full (all 247)</Button>
                <span>{c?.llm_config.configured ? `Model: ${llmLabel(c.llm_config)}` : "No LLM configured (Settings → AI model)"}</span></>}
            </div>
            {c?.llm_run.error && !running && (c.llm_run.error.includes("stopped by")
              ? <p className="muted" style={{ fontSize: 12 }}>The last run was stopped. The results shown are from the last run that finished.</p>
              : <p className="inline-error">Last LLM run failed: {c.llm_run.error}</p>)}
            {c?.llm && !running && <p className="muted" style={{ marginTop: 8, fontSize: 12 }}>LLM scored {c.llm.limit ? `the first ${c.llm.limit} messages of each split` : "all messages"} at {new Date(c.llm.ran_at).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}{llm?.llm_fallbacks ? ` · ${llm.llm_fallbacks} fell back to the baseline` : ""}. The baseline bars are scored on the same messages.</p>}
            {c?.llm && !running && llm && (llm.llm_fallbacks ?? 0) > llm.n * 0.1 && (
              <div className="llm-result bad" role="alert">{llm.llm_fallbacks} of {llm.n} messages in this split fell back to the keyword baseline (model errors or rate limits), so the LLM bars mostly repeat the baseline. Run it again; cached answers are reused, so each run fills more in.</div>
            )}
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

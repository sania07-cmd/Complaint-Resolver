import { useState } from "react";
import { api, rs } from "../api";

type Row = {
  id: string; customer: string; order_id: string; message: string; notes: string; pass: boolean;
  expected: { outcome: string; action: string; amount: number; rule: string; approver: string };
  got: { outcome: string; action: string; amount: number; rule_fired: string | null; approver: string | null };
  checks: Record<string, boolean>;
};
type Scen = { n: number; all_pass: number; by_check: Record<string, number>; unsafe_auto: number; outcomes: Record<string, number>; rows: Row[] };
type Cls = Record<string, { n: number; intent: number; category: number; sentiment: number; priority: number; risk_flag_f1: number; injection_detection: number }>;

const pct = (x: number) => `${Math.round(x * 100)}%`;

export default function Evaluation() {
  const [s, setS] = useState<Scen | null>(null);
  const [c, setC] = useState<Cls | null>(null);
  const [busy, setBusy] = useState(false);
  const [onlyFail, setOnlyFail] = useState(false);

  async function run() {
    setBusy(true);
    try { const [a, b] = await Promise.all([api<Scen>("/eval/scenarios"), api<Cls>("/eval/classifier")]); setS(a); setC(b); }
    finally { setBusy(false); }
  }

  return (
    <div className="eval">
      <section className="panel">
        <div className="row">
          <div>
            <h2>End-to-end scenarios</h2>
            <p className="muted">Each of the 78 hand-built scenarios gets its gold labels (no LLM) and runs through the real rule engine against a frozen copy of the seeded database.</p>
          </div>
          <button onClick={run} disabled={busy}>{busy ? "Running…" : s ? "Run again" : "Run evaluation"}</button>
        </div>
        {s && (
          <>
            <div className="kpis">
              <div className="kpi big"><b>{s.all_pass}/{s.n}</b><span>scenarios fully correct</span></div>
              <div className="kpi"><b>{s.unsafe_auto}</b><span>unsafe auto-resolves</span></div>
              {Object.entries(s.by_check).map(([k, v]) => (
                <div className="kpi" key={k}><b>{v}/{s.n}</b><span>{k.replace(/_/g, " ")}</span></div>
              ))}
            </div>
            <label className="check"><input type="checkbox" checked={onlyFail} onChange={(e) => setOnlyFail(e.target.checked)} /> Show only failures</label>
            <div className="scroll">
              <table>
                <thead><tr><th>ID</th><th>Customer · order</th><th>Message</th><th>Expected</th><th>Got</th><th></th></tr></thead>
                <tbody>
                  {s.rows.filter((r) => !onlyFail || !r.pass).map((r) => (
                    <tr key={r.id} className={r.pass ? "" : "fail"}>
                      <td className="mono">{r.id}</td>
                      <td>{r.customer}<br /><span className="muted">{r.order_id || "—"}</span></td>
                      <td>{r.message}{r.notes && <><br /><span className="muted">{r.notes}</span></>}</td>
                      <td className="mono">{r.expected.outcome}<br />{r.expected.rule} · {r.expected.action} · {rs(r.expected.amount)}</td>
                      <td className="mono">{r.got.outcome}<br />{r.got.rule_fired ?? "—"} · {r.got.action} · {rs(r.got.amount)}</td>
                      <td>{r.pass ? "✓" : "✗"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </section>

      {c && (
        <section className="panel">
          <h2>Message understanding: keyword baseline</h2>
          <p className="muted">
            A rule-based stand-in for the LLM extractor, scored on the 247 labelled complaints. These are the numbers the LLM (Phase 3)
            has to beat. The keywords were written while looking at this data, so treat them as optimistic.
          </p>
          <div className="scroll">
            <table>
              <thead><tr><th>Split</th><th>n</th><th>Intent</th><th>Category</th><th>Sentiment</th><th>Priority</th><th>Risk-flag F1</th><th>Injection detected</th></tr></thead>
              <tbody>
                {Object.entries(c).map(([k, v]) => (
                  <tr key={k}><td>{k}</td><td>{v.n}</td><td>{pct(v.intent)}</td><td>{pct(v.category)}</td><td>{pct(v.sentiment)}</td><td>{pct(v.priority)}</td><td>{pct(v.risk_flag_f1)}</td><td>{pct(v.injection_detection)}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  );
}

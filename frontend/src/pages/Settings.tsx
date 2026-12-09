/** Read-only administration view of the current refund mode and policy thresholds. */
import { useEffect, useState } from "react";
import { api } from "../api";
import { Badge, Icon } from "../ui";

/* Read-only: shows the policy the running system actually uses. Editing arrives with the config API. */
const MODES: [string, string, string][] = [
  ["AUTO", "Auto up to a cap", "Resolve eligible refunds automatically below your limit."],
  ["APPROVAL", "Approval required", "A team member reviews every proposed cash refund."],
  ["SHADOW", "Shadow, record only", "Calculate outcomes without taking any customer action."],
];
const PARAMS: [string, string, string][] = [
  ["Defect window", "Days after delivery", "10"], ["Damage report window", "Hours after delivery", "48"],
  ["Return window", "Days after delivery", "7"], ["Late-delivery voucher threshold", "Days after promise", "3"], ["Late-delivery voucher", "Amount in rupees", "100"],
];

/** Fetch the active refund mode and render the demo's configured policy references. */
export default function Settings() {
  const [mode, setMode] = useState<string | null>(null);
  useEffect(() => { api<{ cash_refund_execution: string }>("/health").then((h) => setMode(h.cash_refund_execution)); }, []);
  return (
    <div className="page settings-page">
      <div className="page-heading"><div><p className="eyebrow">ADMINISTRATION</p><h1>Resolution settings</h1><p>The decision boundaries and safeguards currently in force.</p></div><Badge tone="amber">Read-only in this demo</Badge></div>
      <div className="settings-grid">
        <div>
          <section className="card setting-section"><div className="setting-head"><span>01</span><div><h2>Cash refund mode</h2><p>How cash refunds move through approval. Set by the server (CASH_REFUND_EXECUTION).</p></div></div>
            <div className="radio-cards">{MODES.map(([k, l, d]) => <label className={mode === k ? "selected" : ""} key={k}><input type="radio" readOnly checked={mode === k} /><span><b>{l}</b><small>{d}</small></span></label>)}</div>
            <label className="cap-input disabled">AUTO-REFUND CAP<div><span>₹</span><input value="1,000" disabled readOnly /></div><small>Refunds above this amount always need approval (only used in Auto mode).</small></label>
          </section>
          <section className="card setting-section"><div className="setting-head"><span>02</span><div><h2>Rule parameters</h2><p>Thresholds used by the decision engine (from policy_params.json).</p></div></div>
            <div className="parameter-table">{PARAMS.map(([a, b, c]) => <label key={a}><span><b>{a}</b><small>{b}</small></span><input value={c} disabled readOnly /></label>)}</div>
          </section>
        </div>
        <aside>
          <section className="card setting-section reference-card"><div className="setting-head"><span>03</span><div><h2>Approval limits</h2><p>Read-only references from access policy.</p></div></div>
            <div><span>Agent approval limit</span><b>₹25,000</b></div><div><span>Auto-approve maximum (rules)</span><b>₹5,000</b></div>
            <p><Icon name="shield" /> Anything above the agent limit needs an admin.</p></section>
        </aside>
      </div>
    </div>
  );
}

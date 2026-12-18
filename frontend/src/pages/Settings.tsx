/** Administration: the AI model (editable) plus the refund mode and policy thresholds (read-only). */
import { useEffect, useState } from "react";
import { api, LLM_CHANGED, llmLabel, post, put, rs, type LlmInfo } from "../api";
import { Badge, Button, Icon } from "../ui";

/* The AI model can be switched live. Refund mode and rule parameters are read-only (set by the server). */
const MODES: [string, string, string][] = [
  ["AUTO", "Auto up to a cap", "Resolve eligible refunds automatically below your limit."],
  ["APPROVAL", "Approval required", "A team member reviews every proposed cash refund."],
  ["SHADOW", "Shadow, record only", "Calculate outcomes without taking any customer action."],
];
const PARAMS: [string, string, string][] = [
  ["Defect window", "Days after delivery", "10"], ["Damage report window", "Hours after delivery", "48"],
  ["Return window", "Days after delivery", "7"], ["Late-delivery voucher threshold", "Days after promise", "3"], ["Late-delivery voucher", "Amount in rupees", "100"],
];

const PROVIDERS: [string, string, string][] = [
  ["openrouter", "OpenRouter", "One key, many hosted models. Needs an API key."],
  ["openai_compatible", "OpenAI-compatible", "Local Ollama / LM Studio, or any /v1/chat/completions API."],
  ["none", "Off: keyword baseline", "No LLM. Messages are read by keyword rules; decisions are unchanged."],
];
const URL_HINT: Record<string, string> = {
  openrouter: "Leave blank for https://openrouter.ai/api/v1",
  openai_compatible: "e.g. http://localhost:11434/v1 for Ollama",
};
type ModelOpt = { id: string; free: boolean };

/** Searchable list of the models the provider offers to this key (unsaved form values included). */
function ModelPicker({ provider, baseUrl, apiKey, onPick, close }:
  { provider: string; baseUrl: string; apiKey: string; onPick: (id: string) => void; close: () => void }) {
  const [models, setModels] = useState<ModelOpt[] | null>(null);
  const [err, setErr] = useState("");
  const [q, setQ] = useState("");
  const [freeOnly, setFreeOnly] = useState(provider === "openrouter");
  useEffect(() => {
    post<{ models: ModelOpt[] }>("/admin/llm/models", { provider, base_url: baseUrl, api_key: apiKey || null })
      .then((r) => setModels(r.models)).catch((e) => setErr((e as Error).message));
  }, [provider, baseUrl, apiKey]);
  const words = q.toLowerCase().split(/\s+/).filter(Boolean);
  const shown = (models ?? []).filter((m) => (!freeOnly || m.free) && words.every((w) => m.id.toLowerCase().includes(w)));
  const anyFree = (models ?? []).some((m) => m.free);
  return (
    <div className="model-picker" role="dialog" aria-label="Available models">
      <div className="model-picker-head">
        <input autoFocus value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search models, e.g. llama 70b" spellCheck={false}
          onKeyDown={(e) => { if (e.key === "Escape") close(); if (e.key === "Enter" && shown[0]) { e.preventDefault(); onPick(shown[0].id); } }} />
        {anyFree && <label className="free-only"><input type="checkbox" checked={freeOnly} onChange={(e) => setFreeOnly(e.target.checked)} /> Free only</label>}
        <button type="button" className="icon-close" onClick={close} aria-label="Close"><Icon name="x" size={15} /></button>
      </div>
      {err ? <p className="inline-error" style={{ margin: 12 }}>{err}</p>
        : models === null ? <p className="muted" style={{ margin: 12 }}>Asking the provider which models this key can use…</p>
        : <>
          <ul>{shown.slice(0, 80).map((m) => (
            <li key={m.id}><button type="button" onClick={() => onPick(m.id)}><code>{m.id}</code>{m.free && <Badge tone="green">free</Badge>}</button></li>))}
            {shown.length === 0 && <li className="muted" style={{ padding: 12 }}>No model matches.</li>}
          </ul>
          <p className="model-picker-foot">{shown.length > 80 ? `Showing 80 of ${shown.length}. Type to narrow it down.` : `${shown.length} model${shown.length === 1 ? "" : "s"}`} · from the provider's live list</p>
        </>}
    </div>
  );
}

type TestResult = { ok: boolean; error?: string; model?: string; latency_ms?: number; json_mode?: string; labels?: Record<string, string>; raw_reply?: string };

/** Live LLM settings: provider, model, URL, write-only key; save, test, or reset to .env. */
function AiModel() {
  const [info, setInfo] = useState<LlmInfo | null>(null);
  const [form, setForm] = useState({ provider: "none", model: "", base_url: "", api_key: "" });
  const [busy, setBusy] = useState<"" | "save" | "test" | "reset">("");
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [test, setTest] = useState<TestResult | null>(null);
  const [picking, setPicking] = useState(false);

  const apply = (i: LlmInfo) => {
    setInfo(i);
    const isDefaultUrl = i.provider === "openrouter" && i.base_url === "https://openrouter.ai/api/v1";
    setForm({ provider: i.provider, model: i.model ?? "", base_url: isDefaultUrl ? "" : i.base_url ?? "", api_key: "" });
    window.dispatchEvent(new Event(LLM_CHANGED));
  };
  useEffect(() => { api<LlmInfo>("/admin/llm").then(apply).catch((e) => setMsg({ ok: false, text: e.message })); }, []);

  const run = async (kind: "save" | "test" | "reset", fn: () => Promise<void>) => {
    setBusy(kind); setMsg(null); if (kind !== "test") setTest(null);
    try { await fn(); } catch (e) { setMsg({ ok: false, text: (e as Error).message }); } finally { setBusy(""); }
  };
  const save = () => run("save", async () => {
    const body = { provider: form.provider, model: form.model, base_url: form.base_url, api_key: form.api_key || null };
    apply(await put<LlmInfo>("/admin/llm", body));
    setMsg({ ok: true, text: "Saved. New complaints use this setting straight away." });
  });
  const testIt = () => run("test", async () => { setTest(await post<TestResult>("/admin/llm/test")); });
  const reset = () => run("reset", async () => {
    apply(await api<LlmInfo>("/admin/llm", { method: "DELETE" }));
    setMsg({ ok: true, text: "Back to the .env defaults. Any key typed here was forgotten." });
  });

  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, [k]: e.target.value });
  const off = form.provider === "none";
  const keyHint = info?.key_hint ? `${info.key_hint} (from ${info.key_source === "env" ? ".env" : "this page"}) — type to replace` : "Not set";

  return (
    <section className="card setting-section"><div className="setting-head"><span>01</span><div><h2>AI model</h2><p>Which LLM reads customer messages. Rules in code still make every decision.</p></div></div>
      <div className="llm-status"><Badge tone={info?.configured ? "green" : "amber"}>{info?.configured ? "active" : "baseline"}</Badge><span>{llmLabel(info)} · {info?.status ?? "…"}</span></div>
      <div className="radio-cards" style={{ marginTop: 14 }}>{PROVIDERS.map(([k, l, d]) => (
        <label className={form.provider === k ? "selected" : ""} key={k}>
          <input type="radio" name="provider" checked={form.provider === k} onChange={() => setForm({ ...form, provider: k })} />
          <span><b>{l}</b><small>{d}</small></span>
        </label>))}
      </div>
      {!off && <div className="llm-form">
        <div className="model-field">
          <label>MODEL<div className="model-row"><input value={form.model} onChange={set("model")} placeholder={form.provider === "openrouter" ? "vendor/model-name" : "e.g. qwen2.5:3b"} spellCheck={false} />
            <Button kind="secondary" onClick={() => setPicking(!picking)}>{picking ? "Close list" : "Browse models"}</Button></div></label>
          {picking && <ModelPicker provider={form.provider} baseUrl={form.base_url} apiKey={form.api_key}
            onPick={(id) => { setForm({ ...form, model: id }); setPicking(false); }} close={() => setPicking(false)} />}
        </div>
        <label>BASE URL<input value={form.base_url} onChange={set("base_url")} placeholder={URL_HINT[form.provider] ?? ""} spellCheck={false} /></label>
        <label>API KEY<input type="password" value={form.api_key} onChange={set("api_key")} placeholder={keyHint} autoComplete="off" spellCheck={false} />
          <small>Kept in server memory only: never saved, logged, or shown again. Not needed for local Ollama.</small></label>
      </div>}
      <div className="llm-actions">
        <Button disabled={!!busy || (!off && !form.model.trim())} onClick={save} icon="check">{busy === "save" ? "Saving…" : "Save"}</Button>
        <Button kind="secondary" disabled={!!busy || !info?.configured} onClick={testIt}>{busy === "test" ? "Testing… (local models can take a minute)" : "Test connection"}</Button>
        {info?.overridden && <Button kind="secondary" disabled={!!busy} onClick={reset}>Reset to .env</Button>}
      </div>
      {msg && <div className={`llm-result ${msg.ok ? "ok" : "bad"}`}>{msg.text}</div>}
      {test && <div className={`llm-result ${test.ok ? "ok" : "bad"}`}>{test.ok
        ? <>Connected to <b>{test.model}</b> in {test.latency_ms} ms ({test.json_mode} mode). Sample read as {test.labels?.intent} / {test.labels?.category} / {test.labels?.sentiment}.</>
        : <>Failed{test.latency_ms != null ? ` after ${test.latency_ms} ms` : ""}: {test.error}{test.raw_reply ? <><br />Model said: <code>{test.raw_reply}</code></> : null}</>}</div>}
    </section>
  );
}

type Prewarm = { running: boolean; done: number; total: number; llm_calls_cached: number; error_count: number; errors: string[]; finished_at: string | null };

/** Before a demo: reset the data, fill the LLM cache with the scripted complaints, or clear the cache. */
function DemoControls() {
  const [pw, setPw] = useState<Prewarm | null>(null);
  const [cache, setCache] = useState<number | null>(null);
  const [busy, setBusy] = useState("");
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const refresh = () => Promise.all([
    api<Prewarm>("/admin/demo/prewarm").then(setPw),
    api<{ cache_entries: number }>("/admin/llm").then((x) => setCache(x.cache_entries)),
  ]).catch(() => {});
  useEffect(() => { refresh(); }, []);
  useEffect(() => {
    if (!pw?.running) return;
    const id = window.setInterval(refresh, 2000);
    return () => window.clearInterval(id);
  }, [pw?.running]);

  const run = async (kind: string, fn: () => Promise<string>) => {
    setBusy(kind); setMsg(null);
    try { setMsg({ ok: true, text: await fn() }); await refresh(); }
    catch (e) { setMsg({ ok: false, text: (e as Error).message }); } finally { setBusy(""); }
  };
  const reset = () => {
    if (!window.confirm("Reset demo data? This deletes every ticket, refund and voucher created in the demo, clears the audit log, and reloads the store. AI settings and the AI cache are kept.")) return;
    run("reset", async () => { await post("/admin/demo/reset"); return "Demo data reset. Ticket numbers start again at T-5531. Customers will need to sign in again if their page errors."; });
  };
  const prewarm = () => run("prewarm", async () => { setPw(await post<Prewarm>("/admin/demo/prewarm")); return "Pre-warm started. It runs in the background; you can leave this page."; });
  const clear = () => run("clear", async () => { const r = await post<{ cleared: number }>("/admin/llm/cache/clear"); return `Cleared ${r.cleared} cached answers.`; });

  return (
    <section className="card setting-section"><div className="setting-head"><span>02</span><div><h2>Demo controls</h2><p>Run these before presenting: reset, then pre-warm, so every scripted complaint is fast and repeatable.</p></div></div>
      <div className="reference-card" style={{ padding: 0 }}>
        <div><span><b>1 · Reset demo data</b><br /><small className="muted">Back to the seeded store. Clears tickets, demo refunds and the audit log.</small></span>
          <Button kind="secondary" disabled={!!busy || !!pw?.running} onClick={reset}>{busy === "reset" ? "Resetting…" : "Reset"}</Button></div>
        <div><span><b>2 · Pre-warm the AI</b><br /><small className="muted">Runs each demo customer's pre-filled complaint once, so live answers come from the cache.</small></span>
          <Button kind="secondary" disabled={!!busy || !!pw?.running} onClick={prewarm}>{pw?.running ? `Running ${pw.done}/${pw.total || "…"}` : "Pre-warm"}</Button></div>
        <div><span><b>AI answer cache</b><br /><small className="muted">{cache == null ? "…" : `${cache} saved answers. Same prompt + same model = instant, identical answer.`}</small></span>
          <Button kind="secondary" disabled={!!busy || !!pw?.running || !cache} onClick={clear}>Clear</Button></div>
      </div>
      {pw && !pw.running && pw.finished_at && <div className={`llm-result ${pw.error_count ? "bad" : "ok"}`}>Last pre-warm finished at {pw.finished_at}: {pw.done} complaints{pw.llm_calls_cached ? `, ${pw.llm_calls_cached} answers already cached` : ""}{pw.error_count ? `, ${pw.error_count} problems (first: ${pw.errors[0]})` : ", no problems"}.</div>}
      {msg && <div className={`llm-result ${msg.ok ? "ok" : "bad"}`}>{msg.text}</div>}
    </section>
  );
}

/** Fetch the active refund mode and render the demo's configured policy references. */
export default function Settings() {
  const [mode, setMode] = useState<string | null>(null);
  const [caps, setCaps] = useState<{ agent: number; auto: number } | null>(null);
  useEffect(() => {
    api<{ cash_refund_execution: string; agent_approval_cap_inr: number; auto_refund_cap_inr: number }>("/health").then((h) => {
      setMode(h.cash_refund_execution); setCaps({ agent: h.agent_approval_cap_inr, auto: h.auto_refund_cap_inr });
    });
  }, []);
  return (
    <div className="page settings-page">
      <div className="page-heading"><div><p className="eyebrow">ADMINISTRATION</p><h1>Resolution settings</h1><p>The decision boundaries and safeguards currently in force.</p></div><Badge tone="amber">Refund policy is read-only</Badge></div>
      <div className="settings-grid">
        <div>
          <AiModel />
          <DemoControls />
          <section className="card setting-section"><div className="setting-head"><span>02</span><div><h2>Cash refund mode</h2><p>How cash refunds move through approval. Set by the server (CASH_REFUND_EXECUTION).</p></div></div>
            <div className="radio-cards">{MODES.map(([k, l, d]) => <label className={mode === k ? "selected" : ""} key={k}><input type="radio" readOnly checked={mode === k} /><span><b>{l}</b><small>{d}</small></span></label>)}</div>
            <label className="cap-input disabled">AUTO-REFUND CAP<div><span>₹</span><input value="1,000" disabled readOnly /></div><small>Refunds above this amount always need approval (only used in Auto mode).</small></label>
          </section>
          <section className="card setting-section"><div className="setting-head"><span>03</span><div><h2>Rule parameters</h2><p>Thresholds used by the decision engine (from policy_params.json).</p></div></div>
            <div className="parameter-table">{PARAMS.map(([a, b, c]) => <label key={a}><span><b>{a}</b><small>{b}</small></span><input value={c} disabled readOnly /></label>)}</div>
          </section>
        </div>
        <aside>
          <section className="card setting-section reference-card"><div className="setting-head"><span>04</span><div><h2>Approval limits</h2><p>Read-only references from access policy.</p></div></div>
            <div><span>Agent approval limit</span><b>{caps ? rs(caps.agent) : "…"}</b></div><div><span>Auto-approve maximum (rules)</span><b>{caps ? rs(caps.auto) : "…"}</b></div>
            <p><Icon name="shield" /> Anything above the agent limit needs an admin.</p></section>
        </aside>
      </div>
    </div>
  );
}

/**
 * Shared API types, authenticated fetch helpers, and display formatters for the frontend.
 * The Vite development server proxies these requests to FastAPI.
 */
export type User = { user_id: string; role: "CUSTOMER" | "AGENT" | "ADMIN"; first_name: string; last_name: string; email: string };
export type Citation = { id: string; title: string; section: string; text: string; version: number; score: number };
export type TraceStep = { gate: string; rule: string; fired: boolean; note: string };
export type Decision = {
  outcome: string; rule_fired: string | null; action: string; amount: number; refund_method: string | null;
  approver: string | null; rule_result: string | null; item: string | null; reasons: string[]; trace: TraceStep[];
};
export type Ticket = {
  ticket_id: string; customer_id: string; order_id: string | null; status: string; message: string;
  outcome: string | null; decision_rule: string | null; approver_role: string | null; execution: string | null;
  reply: string | null; created_at: string; citations: Citation[] | null; decision: Decision | null;
  analysis?: Record<string, unknown> | null;
  messages: { sender: string; body: string; created_at: string }[];
  actions: { id: number; action_type: string; amount_inr: number; status: string; execution_mode: string; refund_method: string | null }[];
  agent_cap_inr?: number;   // staff only: the agent approval limit from policy_params.json
  details?: OrderDetails | null;
};
/** What the customer may see about a ticket's order (from the API, owner only). */
export type OrderDetails = {
  items: string; paid_inr: number; payment_mode: string; order_status: string;
  promised_by: string; delivered_at: string | null; tracking: string | null;
};
export type TicketRow = {
  ticket_id: string; customer: string; order_id: string | null; status: string; outcome: string | null;
  decision_rule: string | null; approver_role: string | null; execution: string | null; message: string;
  category: string | null; priority: string | null; amount: number | null; action: string | null; created_at: string;
};
export type Order = {
  order_id: string; status: string; total_amount_inr: number; payment_mode: string; placed_at: string;
  delivered_at: string | null; promised_by: string; shipment_status: string | null; last_scan_location: string | null; items: string;
};

export type LlmInfo = {
  provider: "openrouter" | "openai_compatible" | "none" | string; model: string | null; base_url: string | null;
  configured: boolean; status: string; key_source: "env" | "settings" | null; key_hint: string | null;
  env_default?: { provider: string; model: string; base_url: string }; overridden?: boolean;
};
/** Short label for the active model, e.g. "qwen2.5:3b" or "Keyword baseline". */
export const llmLabel = (l: LlmInfo | null | undefined) => (l?.configured && l.model ? l.model : "Keyword baseline");
/** Fired after Settings changes the model, so the header pill refreshes. */
export const LLM_CHANGED = "resolveiq:llm-changed";

let token = sessionStorage.getItem("token") ?? "";
/** Persist the current bearer token in memory and session storage, or clear it on logout. */
export const setToken = (t: string) => { token = t; t ? sessionStorage.setItem("token", t) : sessionStorage.removeItem("token"); };

/**
 * Send a typed request to the backend with JSON and the current bearer token.
 * Throws an Error containing the response detail for non-success status codes.
 */
export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(`/api${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}), ...init.headers },
  });
  if (!res.ok) {
    let msg = `${res.status} ${res.statusText}`;
    try { msg = (await res.json()).detail ?? msg; } catch { /* keep status text */ }
    throw new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
  }
  return res.json() as Promise<T>;
}

/** POST a JSON body through the shared authenticated request helper. */
export const post = <T,>(path: string, body?: unknown) => api<T>(path, { method: "POST", body: body ? JSON.stringify(body) : undefined });
/** PUT a JSON body through the shared authenticated request helper. */
export const put = <T,>(path: string, body: unknown) => api<T>(path, { method: "PUT", body: JSON.stringify(body) });
/** Format an optional integer as Indian-rupee text, using a dash when unavailable. */
export const rs = (n: number | null | undefined) => (n == null ? "—" : `₹${n.toLocaleString("en-IN")}`);
/** Format an optional ISO date for compact Indian-locale display. */
export const day = (iso: string | null) => (iso ? new Date(iso).toLocaleDateString("en-IN", { day: "numeric", month: "short" }) : "—");

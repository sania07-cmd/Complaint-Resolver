// Tiny typed client for the FastAPI backend. Vite proxies /api to it.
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

let token = sessionStorage.getItem("token") ?? "";
export const setToken = (t: string) => { token = t; t ? sessionStorage.setItem("token", t) : sessionStorage.removeItem("token"); };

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

export const post = <T,>(path: string, body?: unknown) => api<T>(path, { method: "POST", body: body ? JSON.stringify(body) : undefined });
export const rs = (n: number | null | undefined) => (n == null ? "—" : `₹${n.toLocaleString("en-IN")}`);
export const day = (iso: string | null) => (iso ? new Date(iso).toLocaleDateString("en-IN", { day: "numeric", month: "short" }) : "—");

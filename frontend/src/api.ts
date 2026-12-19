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
  messages: Message[];
  actions: { id: number; action_type: string; amount_inr: number; status: string; execution_mode: string; refund_method: string | null }[];
  agent_cap_inr?: number;   // staff only: the agent approval limit from policy_params.json
  photos?: { id: number; filename: string | null; content_type: string; size_bytes: number; created_at: string }[];
  details?: OrderDetails | null;
};
/** One chat message; photos are attachment ids (fetch them with photoUrl). */
export type Message = { id?: number; sender: string; body: string; created_at: string; photos?: number[] };
/** A photo ready to send: base64 data and the original file name. */
export type PhotoPayload = { data_b64: string; name: string };

/** Fetch a ticket photo with the bearer token and return a local object URL (revoke it when done). */
export async function photoUrl(id: number): Promise<string> {
  const res = await fetch(`/api/attachments/${id}`, { headers: token ? { Authorization: `Bearer ${token}` } : {} });
  if (!res.ok) throw new Error(`Photo unavailable (${res.status})`);
  return URL.createObjectURL(await res.blob());
}

const MAX_PHOTO_BYTES = 5 * 1024 * 1024;
/** Read a chosen image for upload. Large phone photos are scaled down to 1600 px (JPEG) so they stay well
 *  under the 5 MB limit; the server still checks the type and size itself. */
export async function toPhoto(file: File): Promise<PhotoPayload> {
  if (!/^image\/(jpeg|png|webp)$/.test(file.type)) throw new Error("Please choose a JPG, PNG or WebP photo.");
  let blob: Blob = file;
  try {
    const img = await createImageBitmap(file);
    const scale = Math.min(1, 1600 / Math.max(img.width, img.height));
    if (scale < 1 || file.size > 1.5 * 1024 * 1024) {
      const c = document.createElement("canvas");
      c.width = Math.round(img.width * scale); c.height = Math.round(img.height * scale);
      c.getContext("2d")!.drawImage(img, 0, 0, c.width, c.height);
      blob = await new Promise<Blob>((ok, bad) => c.toBlob((b) => (b ? ok(b) : bad(new Error("Couldn't read that photo."))), "image/jpeg", 0.85));
    }
    img.close();
  } catch { /* keep the original file; the size check below still applies */ }
  if (blob.size > MAX_PHOTO_BYTES) throw new Error("That photo is too large. Please use one under 5 MB.");
  const data_b64 = await new Promise<string>((ok, bad) => {
    const r = new FileReader();
    r.onload = () => ok(String(r.result)); r.onerror = () => bad(new Error("Couldn't read that photo."));
    r.readAsDataURL(blob);
  });
  return { data_b64, name: file.name.slice(0, 120) };
}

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

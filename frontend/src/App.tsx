/** Top-level routing shell: restores authentication and selects role-specific pages. */
import { useEffect, useState, type ReactNode } from "react";
import { api, llmLabel, LLM_CHANGED, setToken, type LlmInfo, type User } from "./api";
import { Badge, Icon, ThemeSelect, syncClock } from "./ui";
import Login from "./pages/Login";
import { Complaint, TicketDetail, Tickets, Voice } from "./pages/Customer";
import { Queue, StaffTicket } from "./pages/Staff";
import Evaluation from "./pages/Evaluation";
import Audit from "./pages/Audit";
import Settings from "./pages/Settings";

export type Page = "complaint" | "tickets" | "ticket" | "voice" | "queue" | "staff-ticket" | "evaluation" | "audit" | "settings";
/** Navigation callback accepting a destination and, for ticket pages, an optional ticket ID. */
export type Go = (page: Page, ticketId?: string) => void;

const NAV: Record<User["role"], [Page, string][]> = {
  CUSTOMER: [["complaint", "New complaint"], ["tickets", "My tickets"], ["voice", "Voice"]],
  AGENT: [["queue", "Ticket queue"], ["evaluation", "Evaluation"], ["audit", "Audit log"]],
  ADMIN: [["queue", "Ticket queue"], ["settings", "Settings"], ["evaluation", "Evaluation"], ["audit", "Audit log"]],
};
const HOME: Record<User["role"], Page> = { CUSTOMER: "complaint", AGENT: "queue", ADMIN: "queue" };

/** Restore authentication, route each role to its permitted pages, and render the app shell. */
export default function App() {
  const [user, setUser] = useState<User | null>(null);
  const [checking, setChecking] = useState(true);
  const [page, setPage] = useState<Page>("complaint");
  const [ticketId, setTicketId] = useState<string | null>(null);

  const [llm, setLlm] = useState<LlmInfo | null>(null);
  // Keep age/SLA labels aligned with the backend's fixed demo clock, and show the active model.
  useEffect(() => {
    const load = () => api<{ now: string; llm: LlmInfo }>("/health").then((h) => { syncClock(h.now); setLlm(h.llm); }).catch(() => {});
    load();
    window.addEventListener(LLM_CHANGED, load);
    return () => window.removeEventListener(LLM_CHANGED, load);
  }, []);
  // Restore the saved session, then route the account to its role's home page.
  useEffect(() => {
    api<User>("/me").then((u) => { setUser(u); setPage(HOME[u.role]); }).catch(() => setToken("")).finally(() => setChecking(false));
  }, []);

  /** Change the visible page, optionally set its ticket context, and reset scroll position. */
  const go: Go = (p, id) => { setPage(p); setTicketId(id ?? null); window.scrollTo(0, 0); };
  /** Install a newly authenticated account and navigate to its role-specific landing page. */
  const onLogin = (u: User) => { setUser(u); go(HOME[u.role]); };
  /** Clear both in-memory and persisted authentication state. */
  const logout = () => { setToken(""); setUser(null); };

  if (checking) return <div className="boot">Loading…</div>;
  if (!user) return <Login onLogin={onLogin} />;

  const nav = NAV[user.role];
  let content: ReactNode;
  if (user.role === "CUSTOMER") {
    content = page === "tickets" ? <Tickets go={go} />
      : page === "ticket" && ticketId ? <TicketDetail id={ticketId} go={go} />
      : page === "voice" ? <Voice go={go} />
      : <Complaint user={user} go={go} />;
  } else {
    content = page === "staff-ticket" && ticketId ? <StaffTicket id={ticketId} user={user} go={go} />
      : page === "evaluation" ? <Evaluation />
      : page === "audit" ? <Audit />
      : page === "settings" && user.role === "ADMIN" ? <Settings />
      : <Queue go={go} />;
  }
  const activeNav = page === "staff-ticket" ? "queue" : page === "ticket" ? "tickets" : page;
  const tone = user.role === "CUSTOMER" ? "purple" : user.role === "AGENT" ? "blue" : "dark";

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="top-inner">
          <button className="brand" onClick={() => go(HOME[user.role])}><span className="brand-mark">R</span><span>ResolveIQ <b>Complaint Resolver</b></span></button>
          <nav>{nav.map(([p, label]) => <button key={p} className={activeNav === p ? "active" : ""} onClick={() => go(p)}>{label}</button>)}</nav>
          <div className="account">
            {user.role !== "CUSTOMER" && llm && <span className="llm-pill" title={llm.status}><i className={llm.configured ? "on" : ""} />AI: {llmLabel(llm)}</span>}
            <ThemeSelect />
            <span>{user.first_name} {user.last_name}</span>
            <Badge tone={tone}>{user.role.toLowerCase()}</Badge>
            <button className="logout" onClick={logout}><Icon name="logout" size={17} /><span>Log out</span></button>
          </div>
        </div>
      </header>
      <main>{content}</main>
      <footer>ResolveIQ demo · Decisions are traceable, reviewable, and policy-grounded. An LLM reads each message; rules in code make every decision.</footer>
    </div>
  );
}

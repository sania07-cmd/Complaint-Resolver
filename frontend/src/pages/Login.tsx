/** Login screen with password authentication and one-click demo account shortcuts. */
import { useEffect, useState } from "react";
import { api, post, setToken, type User } from "../api";
import { Badge, Button, Icon, ThemeSelect, initials } from "../ui";

type Demo = { name: string; email: string; scenario: string; sample_message?: string; orders?: string };

/** Fetch demo accounts and submit credentials before notifying the app of successful login. */
export default function Login({ onLogin }: { onLogin: (u: User) => void }) {
  const [demo, setDemo] = useState<{ customers: Demo[]; staff: Demo[]; password: string } | null>(null);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => { api<typeof demo>("/demo-accounts").then(setDemo).catch((e) => setErr(String(e.message))); }, []);

  /** Authenticate the typed credentials or selected demo email, then save session state. */
  async function login(e?: string) {
    setBusy(true); setErr("");
    try {
      const r = await post<{ token: string; user: User }>("/auth/login", { email: e ?? email, password: e ? demo!.password : password });
      setToken(r.token);
      if (e) { const d = demo!.customers.find((c) => c.email === e); if (d?.sample_message) sessionStorage.setItem("sample", d.sample_message); }
      onLogin(r.user);
    } catch (x) { setErr((x as Error).message); } finally { setBusy(false); }
  }

  /** Render one demo account shortcut with its role tone and optional name initials. */
  const account = (d: Demo, role: "customer" | "agent" | "admin", sub: string) => (
    <button key={d.email} className="account-card" onClick={() => login(d.email)} disabled={busy}>
      <span className={`avatar ${role === "customer" ? "" : "dark"}`}>{initials(d.name)}</span>
      <span><b>{d.name.replace(/\s*\(.*\)/, "")}</b><small>{sub}</small></span>
      <Badge tone={role === "customer" ? "purple" : role === "agent" ? "blue" : "dark"}>{role}</Badge><Icon name="arrow" />
    </button>
  );

  return (
    <div className="login-page">
      <header className="login-header">
        <div className="brand"><span className="brand-mark">R</span><span>ResolveIQ <b>Complaint Resolver</b></span></div>
        <div className="login-header-actions"><span>Decision support for every complaint</span><ThemeSelect /></div>
      </header>
      <main className="login-main">
        <section className="login-intro">
          <Badge tone="purple">POLICY-FIRST RESOLUTION</Badge>
          <h1>Every complaint,<br />resolved with clarity.</h1>
          <p>Fast answers for customers. Explainable decisions for your team. Every outcome grounded in policy.</p>
          <div className="trust-row"><span><Icon name="shield" /> Auditable</span><span><Icon name="clock" /> Fast</span><span><Icon name="file" /> Consistent</span></div>
        </section>
        <section className="login-panels">
          <form className="card sign-in" onSubmit={(e) => { e.preventDefault(); login(); }}>
            <div><p className="eyebrow">WELCOME BACK</p><h2>Sign in</h2><p className="muted">Use your work or customer account.</p></div>
            <label>Email address<input placeholder="you@example.com" type="email" value={email} onChange={(e) => setEmail(e.target.value)} /></label>
            <label>Password<input placeholder="Enter your password" type="password" value={password} onChange={(e) => setPassword(e.target.value)} /></label>
            {err && <div className="error-box">{err}</div>}
            <Button type="submit" className="full" disabled={busy || !email || !password}>Sign in <Icon name="arrow" /></Button>
            {demo && <p className="muted">Every demo account uses the password <code>{demo.password}</code>.</p>}
          </form>
          <div className="demo-card">
            <div><p className="eyebrow">EXPLORE THE DEMO</p><h3>Choose an account</h3></div>
            {!demo && !err && <p className="muted">Loading demo accounts…</p>}
            {demo && <>
              <p className="section-label">STAFF</p>
              {demo.staff.map((s) => account(s, /admin|meera/i.test(s.name + s.scenario) ? "admin" : "agent", s.scenario))}
              <p className="section-label">CUSTOMERS · {demo.customers.length} scenarios</p>
              <div className="demo-scroll">{demo.customers.map((c) => account(c, "customer", c.scenario))}</div>
            </>}
          </div>
        </section>
      </main>
      <div className="login-footer">Secure demo environment · No real customer data</div>
    </div>
  );
}

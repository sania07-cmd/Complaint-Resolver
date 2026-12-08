import { useEffect, useState } from "react";
import { api, post, setToken, type User } from "../api";

type Demo = { name: string; email: string; scenario: string; sample_message?: string; orders?: string };

export default function Login({ onLogin }: { onLogin: (u: User) => void }) {
  const [demo, setDemo] = useState<{ customers: Demo[]; staff: Demo[]; password: string } | null>(null);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => { api<typeof demo>("/demo-accounts").then(setDemo).catch((e) => setErr(String(e.message))); }, []);

  async function login(e?: string) {
    setBusy(true); setErr("");
    try {
      const r = await post<{ token: string; user: User }>("/auth/login", { email: e ?? email, password: e ? demo!.password : password });
      setToken(r.token);
      if (e) { const d = demo!.customers.find((c) => c.email === e); if (d?.sample_message) sessionStorage.setItem("sample", d.sample_message); }
      onLogin(r.user);
    } catch (x) { setErr((x as Error).message); } finally { setBusy(false); }
  }

  return (
    <div className="login">
      <section className="hero">
        <h1>Sign in as a demo account</h1>
        <p>Each customer is set up for one complaint scenario in the seeded store. Pick one, send their complaint, then sign in as Rahul (agent) or Meera (admin) to approve it.</p>
        <form className="manual" onSubmit={(e) => { e.preventDefault(); login(); }}>
          <input aria-label="Email" placeholder="email" value={email} onChange={(e) => setEmail(e.target.value)} />
          <input aria-label="Password" placeholder="password" type="password" value={password} onChange={(e) => setPassword(e.target.value)} />
          <button disabled={busy}>Sign in</button>
        </form>
        {demo && <p className="hint">Every demo account uses the password <code>{demo.password}</code>.</p>}
        {err && <p className="error">{err}</p>}
      </section>

      {demo && (
        <>
          <h2 className="sub">Staff</h2>
          <div className="cards">
            {demo.staff.map((s) => (
              <button key={s.email} className="acct staff" onClick={() => login(s.email)} disabled={busy}>
                <b>{s.name}</b><span>{s.scenario}</span>
              </button>
            ))}
          </div>
          <h2 className="sub">Customers</h2>
          <div className="cards">
            {demo.customers.map((c) => (
              <button key={c.email} className="acct" onClick={() => login(c.email)} disabled={busy}>
                <b>{c.name}</b><span>{c.scenario}</span><small>{c.orders}</small>
              </button>
            ))}
          </div>
        </>
      )}
    </div>
  );
}

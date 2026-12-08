import { useEffect, useState } from "react";
import { api, setToken, type User } from "./api";
import Login from "./pages/Login";
import Customer from "./pages/Customer";
import Staff from "./pages/Staff";

export default function App() {
  const [user, setUser] = useState<User | null>(null);
  const [checking, setChecking] = useState(true);

  useEffect(() => {
    api<User>("/me").then(setUser).catch(() => setToken("")).finally(() => setChecking(false));
  }, []);

  const logout = () => { setToken(""); setUser(null); };

  if (checking) return <div className="boot">Loading…</div>;
  return (
    <>
      <header className="bar">
        <div className="brand"><span className="logo">N</span> NovaBazaar <em>Complaint Resolver</em></div>
        {user && (
          <div className="who">
            <span>{user.first_name} {user.last_name}</span>
            <span className={`role r-${user.role}`}>{user.role.toLowerCase()}</span>
            <button className="ghost" onClick={logout}>Log out</button>
          </div>
        )}
      </header>
      <main>
        {!user && <Login onLogin={setUser} />}
        {user?.role === "CUSTOMER" && <Customer user={user} />}
        {user && user.role !== "CUSTOMER" && <Staff user={user} />}
      </main>
      <footer className="foot">
        Progress demo · deterministic core (rules R1–R22, decision table, execution policy, audit log) on FastAPI + Postgres + React.
        Message understanding uses a keyword baseline until the LLM lands in Phase 3.
      </footer>
    </>
  );
}

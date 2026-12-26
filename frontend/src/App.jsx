import { useCallback, useEffect, useState } from "react";
import { api } from "./api.js";
import Dashboard from "./Dashboard.jsx";
import Website from "./Website.jsx";
import Linked from "./Linked.jsx";
import Identity from "./Identity.jsx";
import DomainCheck from "./DomainCheck.jsx";
import Agent from "./Agent.jsx";

const TABS = [["", "Dashboard"], ["linked", "Linked cases"], ["domain", "Domain check"]];

export default function App() {
  const [route, setRoute] = useState(window.location.hash.slice(1));
  const [status, setStatus] = useState(null);

  const refresh = useCallback(() => api("/status").then(setStatus).catch(() => setStatus(null)), []);

  useEffect(() => {
    const change = () => setRoute(window.location.hash.slice(1));
    window.addEventListener("hashchange", change);
    return () => window.removeEventListener("hashchange", change);
  }, []);
  useEffect(() => { refresh(); }, [route, refresh]);

  const [page, ...rest] = route.split("/").map(decodeURIComponent);

  return (
    <>
      <nav>
        <strong>VALAI</strong>
        {TABS.map(([key, label]) => (
          <a key={key} href={`#${key}`} className={page === key ? "on" : ""}>{label}</a>
        ))}
        <span className="ai">
          {status?.ai ? `Local AI: ${status.ai}` : "Local AI not connected: fixed rules in use"}
        </span>
      </nav>
      <main>
        {page === "website" ? <Website domain={rest[0]} />
          : page === "agent" ? <Agent number={rest[0]} />
          : page === "linked" ? <Linked />
          : page === "identity" ? <Identity kind={rest[0]} value={rest[1]} />
          : page === "domain" ? <DomainCheck />
          : <Dashboard status={status} refresh={refresh} />}
      </main>
      <footer>Prototype running on made-up complaints and dummy websites.</footer>
    </>
  );
}

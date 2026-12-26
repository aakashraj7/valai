import { useEffect, useState } from "react";
import { api, post } from "./api.js";
import { Badge, Card, percent } from "./parts.jsx";

const SECTIONS = [["today", "Today"], ["pending", "Pending"], ["global", "Global"]];

export default function Dashboard({ status, refresh }) {
  const [section, setSection] = useState("today");
  const [complaints, setComplaints] = useState([]);
  const [websites, setWebsites] = useState([]);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  const load = () => {
    api(`/complaints?section=${section}`).then(setComplaints).catch((e) => setMessage(e.message));
    api("/websites").then(setWebsites).catch((e) => setMessage(e.message));
    refresh();
  };
  useEffect(load, [section]);

  async function run(work) {
    setBusy(true);
    try { setMessage(await work()); } catch (e) { setMessage(e.message); }
    setBusy(false);
    load();
  }

  const upload = (event) => {
    const file = event.target.files[0];
    if (!file) return;
    const form = new FormData();
    form.append("file", file);
    event.target.value = "";
    run(async () => {
      const r = await api("/upload", { method: "POST", body: form });
      return `${r.added} complaints added, ${r.clues} clues found, ${r.already_loaded} already loaded.`;
    });
  };

  const analyse = () => run(async () => {
    const r = await post("/analyse");
    return `${r.complaints} complaints read, ${r.websites} websites investigated.`;
  });

  return (
    <>
      <div className="stats">
        {[["Complaints", status?.complaints], ["Clues known", status?.identities],
          ["Websites checked", status?.websites], ["Awaiting review", status?.pending]]
          .map(([label, value]) => <div key={label}><b>{value ?? "-"}</b>{label}</div>)}
      </div>

      <Card title="Daily complaint file">
        <label className="button">
          Upload CSV or XLSX
          <input type="file" accept=".csv,.xlsx" onChange={upload} hidden />
        </label>
        <button onClick={analyse} disabled={busy}>
          {busy ? "Working..." : "Analyse and investigate"}
        </button>
        <a className="button plain" href="/api/export.xlsx">Export to Excel</a>
        {message && <p role="status">{message}</p>}
      </Card>

      {websites.length > 0 && (
        <Card title="Websites, highest risk first">
          <table>
            <thead><tr><th>Website</th><th>Type</th><th>Status</th><th>Risk</th><th>Review</th></tr></thead>
            <tbody>
              {websites.map((w) => (
                <tr key={w.domain}>
                  <td><a href={`#website/${w.domain}`}>{w.domain}</a></td>
                  <td>{w.type}</td>
                  <td>{w.status}</td>
                  <td><Badge text={w.website.level} /> {percent(w.website.percent)}</td>
                  <td>{w.verdict}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}

      <Card title="Complaints" action={
        <div className="tabs">
          {SECTIONS.map(([key, label]) => (
            <button key={key} className={section === key ? "on" : ""} onClick={() => setSection(key)}>
              {label}
            </button>
          ))}
        </div>
      }>
        {complaints.length === 0 ? <p>Nothing here yet.</p> : (
          <table>
            <thead><tr><th>Number</th><th>Complaint</th><th>Clues</th><th>Review</th></tr></thead>
            <tbody>
              {complaints.map((c) => (
                <tr key={c.id}>
                  <td>{c.number}<br /><small>{c.date} - {c.category}</small>
                    <br /><a href={`#agent/${c.number}`}>Investigate with agent</a></td>
                  <td>{c.story}
                    {c.insight && (
                      <><br /><small><b>{c.insight.type}</b> <em>{c.insight.decided_by}</em>
                        {c.insight.channel !== "Unknown" && ` · via ${c.insight.channel}`}
                        {c.insight.names.length > 0 && ` · names: ${c.insight.names.join(", ")}`}
                      </small></>
                    )}
                  </td>
                  <td>
                    {c.clues.filter((k) => k.kind !== "url").map((k) => (
                      <a key={k.kind + k.value} className="chip"
                        href={`#identity/${k.kind}/${encodeURIComponent(k.value)}`}>{k.value}</a>
                    ))}
                  </td>
                  <td>{c.review_status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>
    </>
  );
}

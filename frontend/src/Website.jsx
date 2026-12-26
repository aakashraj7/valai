import { useEffect, useState } from "react";
import { api, post } from "./api.js";
import { Badge, Card, percent } from "./parts.jsx";

const VERDICTS = ["Accepted", "Changed", "Rejected", "Needs further examination", "Benign"];

export default function Website({ domain }) {
  const [data, setData] = useState(null);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [form, setForm] = useState({ officer: "", verdict: "Accepted", website_type: "", remarks: "" });

  const load = () =>
    api(`/websites/${domain}`).then((d) => {
      setData(d);
      setForm((f) => ({ ...f, website_type: d.review?.website_type || d.type }));
    }).catch((e) => setMessage(e.message));
  useEffect(() => { load(); }, [domain]);

  async function run(work) {
    setBusy(true);
    try { setMessage(await work()); await load(); } catch (e) { setMessage(e.message); }
    setBusy(false);
  }

  if (!data) return <p>{message || "Loading..."}</p>;
  const visit = data.visits[0];
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });
  const ready = data.notice_checks.every((c) => c.ok);

  return (
    <>
      <h1>{data.domain} <Badge text={data.website.level} /></h1>
      <p>{data.type} - {data.status}{data.review && ` - ${data.review.verdict} by ${data.review.officer}`}</p>
      {message && <p className="note" role="status">{message}</p>}

      <div className="two">
        <Card title="Risk score">
          <p>
            Website risk <b>{percent(data.website.percent)}</b> ({data.website.found} of {data.website.checked} points)
            <br />Payment risk <b>{percent(data.payment.percent)}</b> ({data.payment.level})
            <br />Confidence <b>{data.website.confidence}%</b>
          </p>
          {data.website.note && <p className="note">{data.website.note}</p>}
          <table>
            <tbody>
              {data.signs.map((s) => (
                <tr key={s.name} className={s.found ? "hit" : ""}>
                  <td>{s.name}<br /><small>{s.proof}</small></td>
                  <td>{s.points}</td>
                  <td>{s.found === null ? "Not checked" : s.found ? "Found" : "No"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>

        <Card title="Why? Every step, with its reason">
          <ol className="why">
            {data.why.map((a) => (
              <li key={a.id}>
                <b>{a.action}</b> <Badge text={a.decided_by} />
                <br />{a.reason}
                <br /><small>{a.proof && `Proof: ${a.proof}. `}{a.result && `Result: ${a.result}`}</small>
              </li>
            ))}
          </ol>
        </Card>
      </div>

      {visit && (
        <Card title={`Evidence - ${visit.result}`} action={
          <div>
            <button onClick={() => run(async () => {
              const r = await api(`/evidence/${visit.id}/verify`);
              const changed = Object.entries(r.files).filter(([, ok]) => !ok).map(([name]) => name);
              return changed.length ? `CHANGED after capture: ${changed.join(", ")}`
                : `All ${Object.keys(r.files).length} files match their SHA-256. Why trail intact: ${r.trail_intact ? "yes" : "NO"}.`;
            })}>Verify evidence</button>
            <button disabled={busy} onClick={() => run(async () => {
              const r = await post(`/websites/${domain}/recheck`);
              return r.changes.length ? `ALERT: ${r.changes.join("; ")}` : "No important change found.";
            })}>{busy ? "Working..." : "Check again"}</button>
          </div>
        }>
          {visit.changes.map((c) => <p key={c} className="alert">{c}</p>)}
          <p>
            {visit.final_url}<br /><small>Captured {visit.at}</small>
            {visit.payments.map((p) => (
              <span key={p.value} className="chip">{p.mode}: {p.value}</span>
            ))}
          </p>
          <div className="shots">
            {visit.screenshots.map((name) => (
              <a key={name} href={`/api/evidence/${visit.id}/${name}`} target="_blank" rel="noreferrer">
                <img src={`/api/evidence/${visit.id}/${name}`} alt={name} />{name}
              </a>
            ))}
          </div>
        </Card>
      )}

      <div className="two">
        <Card title="Officer verification">
          <input placeholder="Officer name" value={form.officer} onChange={set("officer")} />
          <select value={form.verdict} onChange={set("verdict")}>
            {VERDICTS.map((v) => <option key={v}>{v}</option>)}
          </select>
          <input placeholder="Website type" value={form.website_type} onChange={set("website_type")} />
          <textarea placeholder="Remarks" value={form.remarks} onChange={set("remarks")} />
          <button onClick={() => run(async () => {
            await post("/review", { subject: domain, ...form });
            return "Decision saved.";
          })}>Save decision</button>
        </Card>

        <Card title="Draft notice">
          <ul>
            {data.notice_checks.map((c) => <li key={c.check}>{c.ok ? "✅" : "⬜"} {c.check}</li>)}
          </ul>
          {ready
            ? <><a className="button" href={`/api/websites/${domain}/notice`}>Download draft (Word)</a>
              <a className="button plain" href={`/api/websites/${domain}/notice?format=pdf`}>Download draft (PDF)</a></>
            : <p>The draft unlocks when every check passes.</p>}
          <p><small>VALAI never sends a notice.</small></p>
        </Card>
      </div>

      <Card title="Complaints naming this website">
        <ul>{data.complaints.map((c) => <li key={c.id}>{c.number} - {c.date} - {c.category}</li>)}</ul>
      </Card>
    </>
  );
}

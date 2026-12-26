import { useState } from "react";
import { api } from "./api.js";
import { Card } from "./parts.jsx";

export default function DomainCheck() {
  const [name, setName] = useState("nic.in");
  const [result, setResult] = useState(null);
  const [message, setMessage] = useState("");

  async function check(event) {
    event.preventDefault();
    setMessage("Looking up...");
    setResult(null);
    try {
      setResult(await api(`/domain?name=${encodeURIComponent(name)}`));
      setMessage("");
    } catch (e) { setMessage(e.message); }
  }

  const show = (value) => (Array.isArray(value) ? value.join(", ") : String(value || "-"));

  return (
    <Card title="Live domain details">
      <form onSubmit={check}>
        <input value={name} onChange={(e) => setName(e.target.value)} />
        <button>Look up</button>
      </form>
      <p><small>Only the domain name is sent to the registry.</small></p>
      <p>{message}</p>
      {result && ["registration", "certificate", "ip_addresses"].map((key) => (
        <div key={key}>
          <h3>{key.replace("_", " ")}</h3>
          <table>
            <tbody>
              {Array.isArray(result[key])
                ? <tr><td>{show(result[key])}</td></tr>
                : Object.entries(result[key]).map(([k, v]) => <tr key={k}><th>{k.replace("_", " ")}</th><td>{show(v)}</td></tr>)}
            </tbody>
          </table>
        </div>
      ))}
    </Card>
  );
}

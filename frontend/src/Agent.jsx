import { useEffect, useState } from "react";
import { post } from "./api.js";
import { Badge, Card } from "./parts.jsx";

export default function Agent({ number }) {
  const [steps, setSteps] = useState(null);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => { setSteps(null); setMessage(""); }, [number]);

  async function start() {
    setBusy(true);
    setSteps(null);
    setMessage("");
    try {
      setSteps((await post(`/complaints/${number}/agent`)).steps);
    } catch (e) { setMessage(e.message); }
    setBusy(false);
  }

  return (
    <Card title={`Case agent: ${number}`}>
      <p>
        At each step the code lists the allowed actions, and the local AI picks one. Without a
        model, fixed rules pick in a set order. Each step shows who decided. A reason written by the
        AI is its own opinion and can be wrong; the result line is what the system actually found.
      </p>
      <button onClick={start} disabled={busy}>{busy ? "Investigating..." : "Start"}</button>
      {message && <p className="alert">{message}</p>}
      {steps && (
        <ol className="why">
          {steps.map((s, i) => (
            <li key={i}>
              <b>{s.action}</b> <Badge text={s.decided_by} />
              <br />{s.decided_by === "AI" && <em>AI's reason: </em>}{s.reason}
              <br /><small>Result: {s.result}</small>
            </li>
          ))}
        </ol>
      )}
    </Card>
  );
}

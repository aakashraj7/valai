import { useEffect, useState } from "react";
import { api } from "./api.js";
import { Card } from "./parts.jsx";

function Diagram({ item }) {
  const clues = [...new Map(item.links.flatMap((l) => l.reasons.filter((r) => r.strong))
    .map((r) => [r.kind + r.value, r])).values()];
  const height = Math.max(item.sites.length, clues.length) * 70 + 20;
  const y = (i, n) => (height / n) * (i + 0.5);
  return (
    <svg viewBox={`0 0 720 ${height}`} role="img" aria-label="Websites joined by shared clues">
      {clues.flatMap((c, i) => item.sites.map((s, j) => (
        <line key={c.value + s} x1="260" y1={y(j, item.sites.length)} x2="460" y2={y(i, clues.length)} />
      )))}
      {item.sites.map((s, j) => (
        <a key={s} href={`#website/${s}`}>
          <rect x="20" y={y(j, item.sites.length) - 22} width="240" height="44" rx="8" />
          <text x="140" y={y(j, item.sites.length) + 5}>{s}</text>
        </a>
      ))}
      {clues.map((c, i) => (
        <g key={c.value} className="clue">
          <rect x="460" y={y(i, clues.length) - 22} width="240" height="44" rx="22" />
          <text x="580" y={y(i, clues.length) + 5}>{c.value}</text>
        </g>
      ))}
    </svg>
  );
}

export default function Linked() {
  const [data, setData] = useState(null);
  useEffect(() => { api("/links").then(setData); }, []);
  if (!data) return <p>Loading...</p>;
  if (!data.cases.length) return <p>No linked case yet. Upload a file and investigate the websites.</p>;

  return (
    <>
      {data.cases.map((item, n) => (
        <Card key={n} title={`Linked operation ${n + 1}: ${item.sites.length} websites, ${item.complaints.length} complaints`}>
          <p>Money lost: <b>Rs {item.money_lost.toLocaleString("en-IN")}</b>. A lead for an officer to confirm, not a final finding.</p>
          <Diagram item={item} />
          <h3>Why they are linked</h3>
          <ul>
            {item.links.map((l) => (
              <li key={l.a + l.b}>{l.a} and {l.b}: {l.reasons.map((r) => `${r.label} ${r.value}`).join("; ")}</li>
            ))}
          </ul>
          {item.leads.length > 0 && <h3>Leads to check (one shared clue only)</h3>}
          <ul>
            {item.leads.map((c) => <li key={c.number}>{c.number} ({c.category}, {c.date}) shares {c.shared}</li>)}
          </ul>
        </Card>
      ))}
      {data.not_linked.length > 0 && (
        <Card title="Looked similar, but not linked">
          <ul>
            {data.not_linked.map((p) => (
              <li key={p.a + p.b}>{p.a} and {p.b}: only {p.reasons.map((r) => r.label.toLowerCase()).join(", ")}. {p.why}.</li>
            ))}
          </ul>
        </Card>
      )}
    </>
  );
}

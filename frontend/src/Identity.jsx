import { useEffect, useState } from "react";
import { api } from "./api.js";
import { Card } from "./parts.jsx";

export default function Identity({ kind, value }) {
  const [data, setData] = useState(null);
  useEffect(() => {
    api(`/identity?kind=${kind}&value=${encodeURIComponent(value)}`).then(setData);
  }, [kind, value]);
  if (!data) return <p>Loading...</p>;
  return (
    <Card title={`${kind}: ${value}`}>
      <p>Seen in {data.complaints.length} complaint(s), oldest first.</p>
      <table>
        <tbody>
          {data.complaints.map((c) => (
            <tr key={c.id}>
              <td>{c.date}</td><td>{c.number}</td><td>{c.category}</td><td>Rs {c.amount}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Card>
  );
}

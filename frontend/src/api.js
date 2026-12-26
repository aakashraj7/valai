export async function api(path, options) {
  const reply = await fetch(`/api${path}`, options);
  if (!reply.ok) {
    const body = await reply.json().catch(() => ({}));
    throw new Error(body.detail || `Request failed (${reply.status})`);
  }
  return reply.json();
}

export const post = (path, body) =>
  api(path, {
    method: "POST",
    headers: body && { "Content-Type": "application/json" },
    body: body && JSON.stringify(body),
  });

async function req(path, opts = {}) {
  const r = await fetch(path, opts);
  if (!r.ok) {
    let msg = r.statusText;
    try { msg = (await r.json()).detail || msg; } catch { /* ignore */ }
    throw new Error(msg);
  }
  return r.json();
}

export const api = {
  config: () => req("/api/config"),
  patients: () => req("/api/patients"),
  patient: (id) => req(`/api/patients/${id}`),
  createPatient: (body) =>
    req("/api/patients", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }),
  startCall: (id) => req(`/api/patients/${id}/calls`, { method: "POST" }),
  turnText: (cid, text) => {
    const f = new FormData();
    f.append("text", text);
    return req(`/api/calls/${cid}/turn`, { method: "POST", body: f });
  },
  turnAudio: (cid, blob) => {
    const f = new FormData();
    f.append("audio", blob, blob.type.includes("wav") ? "speech.wav" : "speech.webm");
    return req(`/api/calls/${cid}/turn`, { method: "POST", body: f });
  },
  syncCall: (cid) => req(`/api/calls/${cid}/sync`, { method: "POST" }),
  phoneCall: (id) => req(`/api/patients/${id}/phone-call`, { method: "POST" }),
  endCall: (cid) => req(`/api/calls/${cid}/end`, { method: "POST" }),
  brief: (id) => req(`/api/patients/${id}/brief`),
  transcript: (cid) => req(`/api/calls/${cid}/transcript`),
  resolveFlag: (fid) => req(`/api/flags/${fid}/resolve`, { method: "POST" }),
};

export function timeAgo(ts) {
  if (!ts) return "never";
  const s = Date.now() / 1000 - ts;
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`;
  const d = Math.floor(s / 86400);
  return d === 1 ? "yesterday" : `${d} days ago`;
}

export function fmtDate(ts) {
  return new Date(ts * 1000).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
}

export const maskEmail = (e = "") => {
  const [u, d] = String(e).split("@");
  if (!d) return e;
  const head = u.length <= 2 ? u[0] || "" : u.slice(0, 2);
  return `${head}${"•".repeat(Math.min(Math.max(u.length - 3, 2), 6))}${u.slice(-1)}@${d}`;
};

export const maskDigits = (v = "", keep = 4) => {
  const s = String(v);
  return s.length <= keep ? s : `${"•".repeat(Math.min(s.length - keep, 8))}${s.slice(-keep)}`;
};

export const maskName = (n = "") =>
  String(n).trim().split(/\s+/).map((p) => (p.length <= 2 ? p : p[0] + "•".repeat(Math.min(p.length - 2, 5)) + p.slice(-1))).join(" ");

export const maskIfsc = (v = "") => (v ? `${String(v).slice(0, 4)}•••••••` : v);
export const maskPan = (v = "") => (v ? `${String(v).slice(0, 2)}••••••${String(v).slice(-2)}` : v);
export const maskUpi = (v = "") => { const [u, d] = String(v).split("@"); return d ? `${u.slice(0, 2)}•••••@${d}` : maskDigits(v); };

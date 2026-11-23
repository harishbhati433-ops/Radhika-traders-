import { useEffect, useState } from "react";
import api from "./api";

export const DEFAULT_HOME_STATS = [
  { key: "paid", value: "₹75L+", label: "Paid to Partners" },
  { key: "turnover", value: "₹1Cr+", label: "Annual Business Turnover" },
  { key: "years", value: "7+", label: "Years in the Market" },
];

export function useHomeStats() {
  const [stats, setStats] = useState(DEFAULT_HOME_STATS);
  useEffect(() => { api.get("/home-stats/public").then(({ data }) => Array.isArray(data) && data.length && setStats(data)).catch(() => {}); }, []);
  return stats;
}

// "₹75L+" -> { prefix:"₹", num:75, suffix:"L+" } so only the number animates
export const splitStat = (v) => {
  const m = String(v).match(/^([^\d]*)([\d,]*\.?\d+)(.*)$/);
  if (!m) return { prefix: String(v), num: null, suffix: "" };
  return { prefix: m[1], num: parseFloat(m[2].replace(/,/g, "")), suffix: m[3], decimals: (m[2].split(".")[1] || "").length, grouped: m[2].includes(",") };
};

export const inr = (n, decimals = 0) => Number(n).toLocaleString("en-IN", { minimumFractionDigits: decimals, maximumFractionDigits: decimals });

// Indian short format for admin helper: 7500000 -> ₹75L+, 10000000 -> ₹1Cr+, 142500 -> ₹1,42,500
export const inrShort = (raw, plus = true) => {
  const n = Number(String(raw).replace(/[^\d.]/g, ""));
  if (!n) return "";
  const p = plus ? "+" : "";
  if (n >= 1e7) return `₹${inr(n / 1e7, n % 1e7 ? 1 : 0)}Cr${p}`;
  if (n >= 1e5) return `₹${inr(n / 1e5, n % 1e5 ? 1 : 0)}L${p}`;
  return `₹${inr(n)}${p}`;
};

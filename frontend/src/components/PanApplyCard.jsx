import { useEffect, useState } from "react";
import { CreditCard, ExternalLink, Zap, Building2 } from "lucide-react";
import api from "../lib/api";

// Two official PAN apply links; each tap is logged so admin can follow up with the customer.
export function PanApplyCard() {
  const [links, setLinks] = useState([]);
  useEffect(() => { api.get("/pan/links").then(({ data }) => setLinks(data)).catch(() => {}); }, []);
  if (!links.length) return null;
  const open = (l) => { api.post("/pan/click", { provider: l.key }).catch(() => {}); window.open(l.url, "_blank", "noopener"); };
  return (
    <section className="mt-6 rounded-2xl border border-slate-200 bg-white p-5" data-testid="pan-apply-card">
      <div className="flex items-center gap-2"><CreditCard className="h-5 w-5 text-red-600" /><h2 className="font-display text-base font-bold text-slate-900 md:text-lg">PAN Card Apply</h2></div>
      <p className="mt-1 text-xs text-slate-500 sm:text-sm">PAN zaroori hai demat / bank campaigns ke liye. Official government portals par apply karein:</p>
      <div className="mt-4 grid gap-3 sm:grid-cols-2">
        {links.map((l) => (
          <button key={l.key} type="button" onClick={() => open(l)} data-testid={`pan-link-${l.key}`}
            className={`flex min-h-[64px] items-center gap-3 rounded-xl border p-3.5 text-left transition-colors ${l.key === "epan" ? "border-emerald-200 bg-emerald-50 hover:bg-emerald-100" : "border-sky-200 bg-sky-50 hover:bg-sky-100"}`}>
            <span className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-white ${l.key === "epan" ? "bg-emerald-600" : "bg-sky-600"}`}>{l.key === "epan" ? <Zap className="h-5 w-5" /> : <Building2 className="h-5 w-5" />}</span>
            <span className="min-w-0 flex-1">
              <span className="block text-sm font-bold text-slate-900">{l.label}</span>
              <span className="block text-[11px] text-slate-500">{l.key === "epan" ? "Free · Aadhaar OTP se 10 min mein" : "Physical card · ₹107 fees (govt.)"}</span>
            </span>
            <ExternalLink className="h-4 w-4 shrink-0 text-slate-400" />
          </button>
        ))}
      </div>
    </section>
  );
}

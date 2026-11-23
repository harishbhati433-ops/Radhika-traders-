import { useEffect, useState } from "react";
import { CreditCard, Zap, Building2, ExternalLink, BadgeCheck, Clock3, FileCheck2 } from "lucide-react";
import api from "../lib/api";
import { PanLeadDialog } from "./PanLeadDialog";

const META = {
  epan: { icon: Zap, tag: "100% FREE", sub: "Aadhaar OTP se sirf 10 minute mein · Income Tax Dept. ka official portal", tone: "from-emerald-600 to-emerald-800", badge: "bg-amber-400 text-slate-950" },
  nsdl: { icon: Building2, tag: "PHYSICAL CARD", sub: "Ghar par card delivery · ₹107 govt. fees · Protean (NSDL) official", tone: "from-sky-600 to-sky-900", badge: "bg-white/90 text-sky-900" },
};
const POINTS = [[BadgeCheck, "Sarkari official portals — koi agent, koi extra charge nahi"], [Clock3, "e-PAN turant PDF mein, Demat / Bank campaigns ke liye valid"], [FileCheck2, "Sirf Aadhaar + linked mobile chahiye"]];

// Public homepage section — free PAN card facility (links tracked anonymously for admin)
export function PanFacilitySection() {
  const [links, setLinks] = useState([]);
  const [active, setActive] = useState(null);
  useEffect(() => { api.get("/pan/links/public").then(({ data }) => setLinks(data)).catch(() => {}); }, []);
  if (!links.length) return null;
  const go = (l) => setActive(l);
  return (
    <section className="relative overflow-hidden bg-[#0B0F17] text-white" data-testid="home-pan-facility">
      <div className="pointer-events-none absolute -left-24 top-0 h-72 w-72 rounded-full bg-emerald-600/20 blur-3xl" />
      <div className="pointer-events-none absolute -right-24 bottom-0 h-72 w-72 rounded-full bg-amber-500/15 blur-3xl" />
      <div className="relative mx-auto grid max-w-7xl items-center gap-10 px-6 py-16 lg:grid-cols-5">
        <div className="rt-fade-up lg:col-span-2">
          <span className="inline-flex items-center gap-2 rounded-full border border-emerald-400/40 bg-emerald-400/10 px-3 py-1 text-xs font-bold text-emerald-300"><CreditCard className="h-3.5 w-3.5" /> Free PAN Card Facility</span>
          <h2 className="mt-4 font-display text-3xl font-extrabold leading-tight tracking-tight sm:text-4xl">PAN Card नहीं है? <span className="text-amber-400">Free में बनवाएँ</span> — अभी, यहीं से।</h2>
          <p className="mt-4 text-base text-slate-300">Demat, Credit Card या Bank campaign join करने के लिए PAN ज़रूरी है। Radhika Traders आपको सीधे सरकारी portals पर ले जाता है — बिना किसी फीस या बिचौलिये के।</p>
          <ul className="mt-6 space-y-2.5">
            {POINTS.map(([Icon, t]) => <li key={t} className="flex items-start gap-2.5 text-sm text-slate-200"><Icon className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" /> {t}</li>)}
          </ul>
        </div>
        <div className="grid gap-4 sm:grid-cols-2 lg:col-span-3">
          {links.map((l, i) => {
            const m = META[l.key] || META.epan; const Icon = m.icon;
            return (
              <button key={l.key} type="button" onClick={() => go(l)} data-testid={`home-pan-link-${l.key}`} style={{ animationDelay: `${120 + i * 120}ms` }}
                className={`rt-fade-up group relative overflow-hidden rounded-3xl bg-gradient-to-br p-6 text-left shadow-2xl ring-1 ring-white/10 transition-transform duration-300 hover:-translate-y-1 ${m.tone}`}>
                <span className="pointer-events-none absolute -right-8 -top-8 h-32 w-32 rounded-full bg-white/10 blur-2xl" />
                <div className="flex items-start justify-between gap-3">
                  <span className="inline-flex h-12 w-12 items-center justify-center rounded-2xl bg-white/15 text-white ring-1 ring-white/20"><Icon className="h-6 w-6" /></span>
                  <span className={`rounded-full px-2.5 py-1 text-[10px] font-extrabold tracking-wide ${m.badge}`}>{m.tag}</span>
                </div>
                <div className="mt-6 font-display text-xl font-extrabold leading-snug">{l.label}</div>
                <div className="mt-2 text-sm text-white/80">{m.sub}</div>
                <div className="mt-5 inline-flex items-center gap-1.5 rounded-full bg-white px-4 py-2 text-xs font-extrabold text-slate-950 transition-colors group-hover:bg-amber-300">Apply Now <ExternalLink className="h-3.5 w-3.5" /></div>
              </button>
            );
          })}
        </div>
      </div>
      <PanLeadDialog link={active} onClose={() => setActive(null)} />
    </section>
  );
}

import { useState } from "react";
import { Link } from "react-router-dom";
import api from "../lib/api";
import { useLivePoll } from "../lib/useLivePoll";
import { useT } from "../lib/i18n";
import { LineChart, Coins, PiggyBank, CreditCard, ShieldCheck, Landmark, Megaphone, Briefcase, ChevronRight, Sparkles } from "lucide-react";

const ICONS = [
  [/demat|trading|stock/i, LineChart, "from-red-500 to-rose-700", "bg-red-50"],
  [/mutual|sip|fund|invest/i, Coins, "from-amber-400 to-orange-600", "bg-amber-50"],
  [/saving|bank|account/i, PiggyBank, "from-emerald-400 to-emerald-700", "bg-emerald-50"],
  [/credit|card/i, CreditCard, "from-sky-400 to-indigo-600", "bg-sky-50"],
  [/insur|policy/i, ShieldCheck, "from-violet-400 to-violet-700", "bg-violet-50"],
  [/loan|emi/i, Landmark, "from-pink-400 to-rose-600", "bg-pink-50"],
  [/market|digital|app/i, Megaphone, "from-fuchsia-400 to-purple-600", "bg-fuchsia-50"],
];
const pick = (name) => ICONS.find(([rx]) => rx.test(name)) || [null, Briefcase, "from-slate-500 to-slate-700", "bg-slate-50"];
const inr = (n) => `₹${Number(n || 0).toLocaleString("en-IN")}`;

export function EarnGrid() {
  const t = useT();
  const [d, setD] = useState(null);
  useLivePoll(() => { api.get("/earn-categories").then(({ data }) => setD(data)).catch(() => {}); }, [], 45000);
  if (!d || !d.items?.length) return null;
  return (
    <section className="mt-6" data-testid="earn-grid">
      <div className="mb-3 flex items-end justify-between gap-3">
        <div>
          <h2 className="font-display text-base font-extrabold tracking-tight text-slate-900 md:text-lg">
            {t("Share & Earn")} <span className="text-emerald-600">{t("up to")} {inr(d.top_payout)}</span><span className="text-slate-400"> · {t("per customer")}</span>
          </h2>
          <p className="text-xs text-slate-500">{d.total_offers} {t("live offers")} · {t("payouts update automatically")}</p>
        </div>
        <Link to="/app/my-campaigns" data-testid="earn-grid-see-all" className="inline-flex shrink-0 items-center gap-1 rounded-full bg-slate-100 px-3.5 py-1.5 text-xs font-bold text-slate-800 hover:bg-slate-900 hover:text-white">
          {t("See All")} <ChevronRight className="h-3.5 w-3.5" />
        </Link>
      </div>
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
        {d.items.map((c, i) => {
          const [, Icon, grad, soft] = pick(c.name);
          return (
            <Link key={c.slug} to={`/app/my-campaigns?category=${encodeURIComponent(c.name === "More Offers" ? "" : c.name)}`} data-testid={`earn-card-${c.slug}`}
              className={`group relative overflow-hidden rounded-2xl border border-slate-200 ${soft} p-4 transition-[transform,box-shadow] hover:-translate-y-0.5 hover:shadow-lg`} style={{ animationDelay: `${i * 60}ms` }}>
              <div className="relative z-10 flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <div className="truncate font-display text-base font-bold text-slate-900">{c.name}</div>
                  <div className="mt-2 text-[11px] font-semibold uppercase tracking-wider text-slate-500">{t("upto")}</div>
                  <div className="font-mono text-2xl font-extrabold leading-none text-slate-900" data-testid={`earn-card-payout-${c.slug}`}>{inr(c.max_payout)}</div>
                  <div className="mt-2 text-[11px] font-semibold text-slate-500">{c.count} {c.count === 1 ? t("offer") : t("offers")}</div>
                </div>
                <span className={`inline-flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br text-white shadow-md transition-transform group-hover:scale-110 ${grad}`}><Icon className="h-6 w-6" /></span>
              </div>
              <Sparkles className="absolute -bottom-3 -right-3 h-16 w-16 text-white/60" />
            </Link>
          );
        })}
      </div>
    </section>
  );
}

import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api from "../lib/api";
import { celebrate } from "./Celebration";
import { PartyPopper, Wallet, X } from "lucide-react";

export function LeadFundCelebration() {
  const [items, setItems] = useState([]);
  useEffect(() => {
    api.get("/me/celebrations").then(({ data }) => { if (data?.length) { setItems(data); celebrate(); } }).catch(() => {});
  }, []);
  if (!items.length) return null;
  const total = items.reduce((s, t) => s + Number(t.amount || 0), 0);
  const close = () => { setItems([]); api.post("/me/celebrations/seen").catch(() => {}); };
  return (
    <div className="fixed inset-0 z-[80] flex items-center justify-center bg-black/60 p-4" data-testid="fund-celebration" onClick={close}>
      <div className="relative w-full max-w-sm overflow-hidden rounded-3xl bg-white text-center shadow-2xl" onClick={(e) => e.stopPropagation()}>
        <div className="bg-gradient-to-br from-emerald-500 to-emerald-700 px-6 pb-8 pt-7 text-white">
          <PartyPopper className="mx-auto h-10 w-10 text-amber-300" />
          <div className="mt-2 font-display text-2xl font-extrabold">Congratulations! 🎉</div>
          <div className="mt-1 text-sm text-emerald-50">बधाई हो! आपके wallet में payout जुड़ गया</div>
          <div className="mt-4 font-mono text-5xl font-extrabold tracking-tight" data-testid="fund-celebration-amount">₹{total.toLocaleString("en-IN")}</div>
          <div className="mt-1 text-xs font-semibold uppercase tracking-wider text-emerald-100">added to your wallet</div>
        </div>
        <div className="px-6 py-5">
          <ul className="space-y-1.5 text-left text-sm">
            {items.map((t) => (
              <li key={t.id} className="flex items-center justify-between gap-2 rounded-xl bg-slate-50 px-3 py-2" data-testid={`fund-celebration-item-${t.id}`}>
                <span className="min-w-0 truncate text-slate-700">{t.description || "Lead payout"}{t.lead_ref && <span className="ml-1 font-mono text-[11px] text-slate-400">{t.lead_ref}</span>}</span>
                <b className="shrink-0 text-emerald-700">₹{Number(t.amount).toLocaleString("en-IN")}</b>
              </li>
            ))}
          </ul>
          <div className="mt-4 flex gap-2">
            <Link to="/app/wallet" onClick={close} data-testid="fund-celebration-wallet" className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-full bg-slate-900 px-4 py-2.5 text-sm font-bold text-white hover:bg-slate-800"><Wallet className="h-4 w-4" /> View Wallet</Link>
            <button onClick={close} data-testid="fund-celebration-close" className="inline-flex items-center justify-center rounded-full border border-slate-300 px-4 py-2.5 text-sm font-bold text-slate-700 hover:bg-slate-50"><X className="h-4 w-4" /></button>
          </div>
        </div>
      </div>
    </div>
  );
}

import { useEffect, useState } from "react";
import { BookOpen, Sparkles, Check } from "lucide-react";
import api from "../lib/api";

// Signup page gift banner: "₹499 e-book FREE for you"
export function EbookSignupBanner() {
  const [e, setE] = useState(null);
  useEffect(() => { api.get("/ebook/public").then(({ data }) => setE(data?.visible ? data : null)).catch(() => {}); }, []);
  if (!e) return null;
  return (
    <div className="relative overflow-hidden rounded-2xl bg-[#0B0F17] p-4 text-white shadow-lg ring-1 ring-amber-400/30" data-testid="signup-ebook-banner">
      <div className="pointer-events-none absolute -right-10 -top-10 h-32 w-32 rounded-full bg-red-600/40 blur-2xl" />
      <div className="pointer-events-none absolute -bottom-10 -left-6 h-28 w-28 rounded-full bg-amber-400/20 blur-2xl" />
      <div className="relative flex items-center gap-3.5">
        <div className="relative flex h-20 w-14 shrink-0 flex-col justify-between rounded-md border border-amber-400/50 bg-gradient-to-br from-slate-800 to-slate-900 p-1.5 shadow-xl">
          <span className="text-[5px] font-bold tracking-widest text-amber-300">RADHIKA TRADERS</span>
          <span className="font-display text-[8px] font-extrabold leading-tight">{e.title}</span>
          <span className="rounded-sm bg-red-600 text-center text-[5px] font-extrabold">FREE</span>
          <span className="absolute -right-2 -top-2 flex h-6 w-6 items-center justify-center rounded-full bg-amber-400 text-slate-950 shadow"><BookOpen className="h-3.5 w-3.5" /></span>
        </div>
        <div className="min-w-0 flex-1">
          <div className="inline-flex items-center gap-1 rounded-full bg-amber-400 px-2 py-0.5 text-[10px] font-extrabold text-slate-950"><Sparkles className="h-3 w-3" /> JOINING GIFT</div>
          <div className="mt-1.5 font-display text-base font-extrabold leading-tight" data-testid="signup-ebook-headline">
            आपको <span className="text-amber-300">₹{e.worth}</span> की E-book <span className="rounded bg-emerald-500 px-1.5 py-0.5 text-xs text-white">FREE</span> मिल रही है
          </div>
          <div className="mt-1 truncate text-xs text-slate-300">📘 {e.title} · {e.chapters.length} अध्याय · PDF + Online Reader</div>
          <div className="mt-1.5 flex flex-wrap gap-x-3 gap-y-0.5 text-[10.5px] text-emerald-300">
            <span className="inline-flex items-center gap-1"><Check className="h-3 w-3" /> Zero investment</span>
            <span className="inline-flex items-center gap-1"><Check className="h-3 w-3" /> Instant access after signup</span>
          </div>
        </div>
      </div>
      <div className="relative mt-3 rounded-lg bg-white/5 px-3 py-1.5 text-center text-[11px] font-bold tracking-wide text-amber-200" data-testid="signup-ebook-hurry">⏰ Hurry up — Join today & claim your benefits!</div>
    </div>
  );
}

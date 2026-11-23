import { useEffect, useRef, useState } from "react";
import { IndianRupee, Building2, CalendarClock } from "lucide-react";
import { splitStat, inr } from "../lib/homeStats";

const ICONS = { paid: IndianRupee, turnover: Building2, years: CalendarClock };

function CountUp({ value }) {
  const { prefix, num, suffix, decimals, grouped } = splitStat(value);
  const [n, setN] = useState(0);
  const ref = useRef(null);
  useEffect(() => {
    if (num === null) return;
    let raf, started = false;
    const run = () => {
      const t0 = performance.now(), dur = 1400;
      const tick = (t) => { const p = Math.min(1, (t - t0) / dur); setN(num * (1 - Math.pow(1 - p, 3))); if (p < 1) raf = requestAnimationFrame(tick); };
      raf = requestAnimationFrame(tick);
    };
    const io = new IntersectionObserver(([e]) => { if (e.isIntersecting && !started) { started = true; run(); io.disconnect(); } }, { threshold: 0.3 });
    if (ref.current) io.observe(ref.current);
    return () => { cancelAnimationFrame(raf); io.disconnect(); };
  }, [num]);
  if (num === null) return <span ref={ref}>{value}</span>;
  const shown = grouped || num >= 1000 ? inr(n, decimals) : n.toFixed(decimals);
  return <span ref={ref}>{prefix}{shown}{suffix}</span>;
}

// Premium key-number cards used in the homepage hero (normal + festival)
export function HomeStats({ stats, tone = "dark" }) {
  const dark = tone === "dark";
  return (
    <div className="mt-8 grid grid-cols-3 gap-2 sm:gap-3" data-testid="home-stats">
      {stats.map((s, i) => {
        const Icon = ICONS[s.key] || IndianRupee;
        return (
          <div key={s.key} data-testid={`home-stat-${s.key}`} style={{ animationDelay: `${150 + i * 120}ms` }}
            className={`rt-fade-up group relative overflow-hidden rounded-2xl border p-3 backdrop-blur-md transition-transform duration-300 hover:-translate-y-1 sm:p-4 ${dark ? "border-white/10 bg-white/[0.06] shadow-[0_8px_30px_rgba(0,0,0,0.25)]" : "border-black/10 bg-white/70 shadow-lg"}`}>
            <span className="pointer-events-none absolute -right-4 -top-4 h-16 w-16 rounded-full bg-amber-400/20 blur-2xl transition-opacity group-hover:opacity-100 sm:h-20 sm:w-20" />
            <span className={`inline-flex h-7 w-7 items-center justify-center rounded-lg sm:h-8 sm:w-8 ${dark ? "bg-amber-400/15 text-amber-300" : "bg-red-600/10 text-red-700"}`}><Icon className="h-3.5 w-3.5 sm:h-4 sm:w-4" /></span>
            <div className={`mt-2 font-display text-xl font-extrabold leading-none tracking-tight sm:text-3xl ${dark ? "text-white" : "text-slate-950"}`} data-testid={`home-stat-${s.key}-value`}><CountUp value={s.value} /></div>
            <div className={`mt-1.5 text-[10px] font-semibold leading-tight sm:text-xs ${dark ? "text-slate-300/90" : "text-slate-600"}`} data-testid={`home-stat-${s.key}-label`}>{s.label}</div>
          </div>
        );
      })}
    </div>
  );
}

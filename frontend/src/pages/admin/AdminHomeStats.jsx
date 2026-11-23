import { useEffect, useState } from "react";
import api, { formatApiErrorDetail } from "../../lib/api";
import { Input } from "../../components/ui/input";
import { Label } from "../../components/ui/label";
import { toast } from "sonner";
import { Loader2, Save, History, Wand2, BarChart3 } from "lucide-react";
import { inrShort } from "../../lib/homeStats";
import { HomeStats } from "../../components/HomeStats";

const fmtAt = (iso) => new Date(iso).toLocaleString("en-IN", { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });

export function AdminHomeStats() {
  const [d, setD] = useState(null);
  const [stats, setStats] = useState([]);
  const [busy, setBusy] = useState(false);
  useEffect(() => { api.get("/admin/home-stats").then(({ data }) => { setD(data); setStats(data.stats); }).catch(() => toast.error("Could not load homepage numbers")); }, []);

  const set = (i, k, v) => setStats(stats.map((s, j) => (j === i ? { ...s, [k]: v } : s)));
  const formatInr = (i) => { const f = inrShort(stats[i].value); if (f) set(i, "value", f); else toast.error("Type a plain number first, e.g. 7500000"); };
  const save = async () => {
    setBusy(true);
    try {
      const { data } = await api.put("/admin/home-stats", { stats });
      setD(data); setStats(data.stats);
      toast.success(data.changed ? `Saved — ${data.changed} change(s) live on homepage` : "No changes to save");
    } catch (err) { toast.error(formatApiErrorDetail(err.response?.data?.detail)); }
    finally { setBusy(false); }
  };

  if (!d) return <Loader2 className="h-5 w-5 animate-spin text-slate-400" />;
  const dirty = JSON.stringify(stats) !== JSON.stringify(d.stats);
  const labelOf = (k) => d.stats.find((s) => s.key === k)?.label || k;
  return (
    <section className="mb-8 rounded-2xl border border-slate-200 bg-white p-5" data-testid="admin-home-stats">
      <div className="flex items-center gap-2"><BarChart3 className="h-5 w-5 text-red-600" /><h3 className="font-display text-base font-bold text-slate-900 md:text-lg">Homepage — Key Numbers</h3></div>
      <p className="mt-1 text-xs text-slate-500 sm:text-sm">Shown in the hero on radhikatraders.net (and in the festival hero + "Paid to partners" card). Use Indian format: ₹75L+, ₹1Cr+, ₹1,42,500. "₹ Format" converts a plain number (e.g. 7500000 → ₹75L+).</p>
      <div className="mt-4 grid gap-3 md:grid-cols-3">
        {stats.map((s, i) => (
          <div key={s.key} className="rounded-xl border border-slate-200 bg-slate-50 p-3" data-testid={`home-stat-edit-${s.key}`}>
            <Label htmlFor={`hs-value-${s.key}`} className="text-xs">Value</Label>
            <div className="mt-1 flex gap-1.5">
              <Input id={`hs-value-${s.key}`} value={s.value} maxLength={20} onChange={(e) => set(i, "value", e.target.value)} data-testid={`home-stat-value-${s.key}`} className="font-display text-lg font-extrabold" />
              {s.key !== "years" && <button type="button" onClick={() => formatInr(i)} title="Convert number to Indian ₹ format" data-testid={`home-stat-format-${s.key}`} className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-slate-200 bg-white px-2 text-[11px] font-bold text-slate-700 hover:bg-slate-100"><Wand2 className="h-3.5 w-3.5" /> ₹ Format</button>}
            </div>
            <Label htmlFor={`hs-label-${s.key}`} className="mt-3 block text-xs">Label</Label>
            <Input id={`hs-label-${s.key}`} value={s.label} maxLength={40} onChange={(e) => set(i, "label", e.target.value)} data-testid={`home-stat-label-${s.key}`} className="mt-1" />
          </div>
        ))}
      </div>
      <div className="mt-4 rounded-2xl bg-[#0B0F17] p-4 sm:p-5" data-testid="home-stats-preview">
        <div className="text-[10px] font-bold uppercase tracking-wider text-slate-400">Live preview</div>
        <HomeStats stats={stats} />
      </div>
      <div className="mt-4 flex items-center justify-end">
        <button type="button" onClick={save} disabled={busy || !dirty} data-testid="home-stats-save" className="inline-flex items-center gap-2 rounded-full bg-red-600 px-5 py-2.5 text-sm font-bold text-white disabled:opacity-50">
          {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />} Save & publish
        </button>
      </div>

      <div className="mt-6 border-t border-slate-100 pt-4" data-testid="home-stats-history">
        <div className="flex items-center gap-2 text-sm font-bold text-slate-800"><History className="h-4 w-4 text-slate-500" /> Change history <span className="rounded-full bg-slate-100 px-2 text-[10px] text-slate-500">{d.history.length}</span></div>
        {!d.history.length ? <p className="mt-2 text-xs text-slate-500" data-testid="home-stats-history-empty">No changes yet — current values are the defaults.</p> : (
          <ul className="mt-3 space-y-2">
            {d.history.map((h, i) => (
              <li key={h.at} className="rounded-xl border border-slate-100 bg-slate-50 px-3 py-2 text-xs" data-testid={`home-stats-history-${i}`}>
                <div className="flex flex-wrap items-center justify-between gap-1 text-slate-500"><span className="font-semibold text-slate-700">{h.by || "Admin"}</span><span>{fmtAt(h.at)}</span></div>
                <ul className="mt-1 space-y-0.5">
                  {h.changes.map((c, j) => (
                    <li key={j} className="text-slate-700"><span className="font-semibold">{labelOf(c.key)}</span> {c.field}: <span className="text-rose-600 line-through">{c.old}</span> → <span className="font-bold text-emerald-700">{c.new}</span></li>
                  ))}
                </ul>
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}

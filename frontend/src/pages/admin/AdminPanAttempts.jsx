import { useEffect, useMemo, useState } from "react";
import { DashboardLayout } from "../../components/DashboardLayout";
import { adminNav } from "./nav";
import api from "../../lib/api";
import { getToken } from "../../lib/portal";
import { toast } from "sonner";
import { PhoneLink } from "../../components/ContactLinks";
import { Input } from "../../components/ui/input";
import { CreditCard, Loader2, Download, FileSpreadsheet, FileText, CalendarDays, Search, RotateCcw } from "lucide-react";

const d2s = (d) => { const z = new Date(d.getTime() - d.getTimezoneOffset() * 60000); return z.toISOString().slice(0, 10); };
const QUICK = {
  today: () => { const t = new Date(); return [d2s(t), d2s(t)]; },
  week: () => { const t = new Date(), f = new Date(t); f.setDate(t.getDate() - ((t.getDay() + 6) % 7)); return [d2s(f), d2s(t)]; },
  month: () => { const t = new Date(); return [d2s(new Date(t.getFullYear(), t.getMonth(), 1)), d2s(t)]; },
  year: () => { const t = new Date(); return [d2s(new Date(t.getFullYear(), 0, 1)), d2s(t)]; },
};
const LABELS = { today: "Today", week: "This Week", month: "This Month", year: "This Year", custom: "Custom" };
const EMPTY = { quick: "", from: "", to: "", q: "" };
const dayOf = (iso) => d2s(new Date(iso));

export default function AdminPanAttempts() {
  const [rows, setRows] = useState(null);
  const [busy, setBusy] = useState("");
  const [f, setF] = useState(EMPTY);
  useEffect(() => { api.get("/admin/pan-attempts").then(({ data }) => setRows(data)).catch(() => setRows([])); }, []);

  const pick = (k) => { if (k === "custom") return setF({ ...f, quick: "custom" }); const [from, to] = QUICK[k](); setF({ ...f, quick: k, from, to }); };
  const shown = useMemo(() => {
    if (!rows) return null;
    const ql = f.q.trim().toLowerCase();
    return rows.filter((r) => { const d = dayOf(r.last_at); return (!f.from || d >= f.from) && (!f.to || d <= f.to) && (!ql || r.name.toLowerCase().includes(ql) || r.mobile.includes(ql)); });
  }, [rows, f]);
  const active = f.from || f.to || f.q;

  const download = async (format) => {
    if (f.from && f.to && f.from > f.to) return toast.error("From date cannot be after To date");
    setBusy(format);
    try {
      const params = new URLSearchParams({ format, date_from: f.from, date_to: f.to, q: f.q });
      const res = await fetch(`${process.env.REACT_APP_BACKEND_URL}/api/admin/pan-attempts/export?${params}`, { headers: { Authorization: `Bearer ${getToken()}` } });
      if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail || "Export failed");
      const blob = await res.blob();
      const name = (res.headers.get("Content-Disposition") || "").split("filename=")[1] || `pan_attempts.${format}`;
      const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = name; a.click(); URL.revokeObjectURL(a.href);
      toast.success(`${res.headers.get("X-Row-Count") ?? shown.length} rows downloaded (${format.toUpperCase()})`);
    } catch (e) { toast.error(e.message); }
    finally { setBusy(""); }
  };

  return (
    <DashboardLayout nav={adminNav} title="PAN Card Attempts">
      <p className="mb-4 text-sm text-slate-500">Everyone who tapped a PAN apply link (Instant e-PAN / NSDL) — from their customer panel or the homepage popup (name + mobile). Follow up to help them finish and join as a partner.</p>

      <div className="mb-4 rounded-2xl border border-slate-200 bg-white p-3 sm:p-4" data-testid="pan-filter-bar">
        <div className="flex flex-wrap items-center gap-1.5">
          <CalendarDays className="mr-1 h-4 w-4 text-slate-400" />
          {Object.keys(LABELS).map((k) => <button key={k} type="button" onClick={() => pick(k)} data-testid={`pan-filter-quick-${k}`} className={`rounded-full px-3 py-1 text-xs font-semibold transition-colors ${f.quick === k ? "bg-slate-900 text-white" : "bg-slate-100 text-slate-700 hover:bg-slate-200"}`}>{LABELS[k]}</button>)}
          {active && <button type="button" onClick={() => setF(EMPTY)} data-testid="pan-filter-reset" className="ml-auto inline-flex items-center gap-1 rounded-full border border-rose-200 px-3 py-1 text-xs font-bold text-rose-700 hover:bg-rose-50"><RotateCcw className="h-3.5 w-3.5" /> Reset</button>}
        </div>
        {(f.quick === "custom" || f.from || f.to) && (
          <div className="mt-3 grid gap-2 sm:grid-cols-2">
            <label className="text-xs font-semibold text-slate-600">From<Input type="date" value={f.from} max={f.to || undefined} onChange={(e) => setF({ ...f, quick: "custom", from: e.target.value })} className="mt-1" data-testid="pan-filter-from" /></label>
            <label className="text-xs font-semibold text-slate-600">To<Input type="date" value={f.to} min={f.from || undefined} onChange={(e) => setF({ ...f, quick: "custom", to: e.target.value })} className="mt-1" data-testid="pan-filter-to" /></label>
          </div>
        )}
        <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
          <span className="relative block w-full sm:w-72"><Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" /><Input value={f.q} onChange={(e) => setF({ ...f, q: e.target.value })} placeholder="Search name or mobile" className="pl-9" data-testid="pan-filter-search" /></span>
          {!!shown?.length && (
            <div className="flex flex-wrap items-center gap-2" data-testid="pan-export">
              <span className="flex items-center gap-1 text-xs font-bold text-slate-600"><Download className="h-3.5 w-3.5" /> Download {shown.length}:</span>
              <button onClick={() => download("xlsx")} disabled={!!busy} data-testid="pan-export-xlsx" className="inline-flex items-center gap-1.5 rounded-full bg-emerald-600 px-3.5 py-1.5 text-xs font-bold text-white hover:bg-emerald-700 disabled:opacity-60">{busy === "xlsx" ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <FileSpreadsheet className="h-3.5 w-3.5" />} Excel</button>
              <button onClick={() => download("csv")} disabled={!!busy} data-testid="pan-export-csv" className="inline-flex items-center gap-1.5 rounded-full bg-slate-800 px-3.5 py-1.5 text-xs font-bold text-white hover:bg-slate-900 disabled:opacity-60">{busy === "csv" ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <FileText className="h-3.5 w-3.5" />} CSV</button>
            </div>
          )}
        </div>
      </div>

      {!shown ? <Loader2 className="h-5 w-5 animate-spin text-slate-400" /> : !shown.length ? (
        <div className="rounded-2xl border border-dashed border-slate-300 p-10 text-center text-sm text-slate-500" data-testid="pan-attempts-empty"><CreditCard className="mx-auto mb-2 h-8 w-8 text-slate-300" />{rows.length ? "No PAN attempts in this period." : "No PAN attempts yet."}</div>
      ) : (
        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white" data-testid="pan-attempts-table">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 text-left text-[11px] font-bold uppercase tracking-wider text-slate-500"><tr><th className="px-4 py-3">Name</th><th className="px-4 py-3">Mobile</th><th className="hidden px-4 py-3 sm:table-cell">Source</th><th className="hidden px-4 py-3 sm:table-cell">Tried</th><th className="px-4 py-3 text-right">Last</th></tr></thead>
            <tbody className="divide-y divide-slate-100">
              {shown.map((r) => (
                <tr key={r.user_id} data-testid={`pan-attempt-${r.user_id}`}>
                  <td className="px-4 py-3 font-semibold text-slate-900">{r.name}</td>
                  <td className="px-4 py-3"><PhoneLink value={r.mobile} /></td>
                  <td className="hidden px-4 py-3 sm:table-cell"><span className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${r.source === "homepage" ? "bg-amber-100 text-amber-800" : "bg-emerald-100 text-emerald-800"}`} data-testid={`pan-attempt-source-${r.user_id}`}>{r.source === "homepage" ? "Homepage visitor" : "Customer"}</span></td>
                  <td className="hidden px-4 py-3 text-xs text-slate-500 sm:table-cell">{r.providers.join(", ")}{r.count > 1 ? ` · ${r.count}×` : ""}</td>
                  <td className="px-4 py-3 text-right text-xs text-slate-500">{new Date(r.last_at).toLocaleString("en-IN", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" })}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </DashboardLayout>
  );
}

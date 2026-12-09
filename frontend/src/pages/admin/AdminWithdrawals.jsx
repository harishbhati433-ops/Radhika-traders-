import { useEffect, useState } from "react";
import { DateFilterBar, EMPTY_FILTER } from "../../components/DateFilterBar";
import { useSearchParams } from "react-router-dom";
import { DashboardLayout } from "../../components/DashboardLayout";
import { adminNav } from "./nav";
import api, { formatApiErrorDetail, fileUrl, API } from "../../lib/api";
import { getToken } from "../../lib/portal";
import { PayoutDetails } from "../../components/PayoutDetails";
import { MarkPaidDialog } from "../../components/MarkPaidDialog";
import { celebrate } from "../../components/Celebration";
import { toast } from "sonner";
import { Check, X, IndianRupee, Receipt, FileText, FileSpreadsheet, Download, Loader2, Eye, EyeOff } from "lucide-react";
import { maskEmail, maskName } from "../../lib/mask";
import { Pager } from "../../components/Pager";
import { useCan } from "../../lib/perm";

const TABS = ["all", "pending", "approved", "paid", "rejected"];
const STATUS = {
  pending: "bg-amber-50 text-amber-700 border-amber-200",
  approved: "bg-sky-50 text-sky-700 border-sky-200",
  paid: "bg-emerald-50 text-emerald-700 border-emerald-200",
  rejected: "bg-rose-50 text-rose-700 border-rose-200",
};

export default function AdminWithdrawals() {
  const [tab, setTab] = useState("all");
  const [list, setList] = useState([]);
  const [paying, setPaying] = useState(null);
  const can = useCan("withdrawals");
  const [params] = useSearchParams();
  const highlight = params.get("highlight");

  const [pg, setPg] = useState({ page: 1, pages: 1, total: 0, limit: 50 });
  const [f, setF] = useState(EMPTY_FILTER);
  const [summary, setSummary] = useState(null);
  const load = (page = pg.page) => api.get("/admin/withdrawals", { params: { ...(tab === "all" ? {} : { status: tab }), page: Number(page) || 1, limit: pg.limit, from_date: f.from || undefined, to_date: f.to || undefined, q: f.q || undefined } })
    .then(({ data }) => { setList(data.items); setSummary(data.summary); setPg({ page: data.page, pages: data.pages, total: data.total, limit: data.limit }); });
  useEffect(() => { const t = setTimeout(() => load(1), f.q ? 300 : 0); return () => clearTimeout(t); }, [tab, f.from, f.to, f.q]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!highlight || !list.length) return;
    const el = document.querySelector(`[data-testid="wd-row-${highlight}"]`);
    if (el) el.scrollIntoView({ behavior: "smooth", block: "center" });
  }, [highlight, list]);

  const [busy, setBusy] = useState("");
  const [privacy, setPrivacy] = useState(false);
  const exportList = async (fmt) => {
    setBusy(fmt);
    try {
      const qs = new URLSearchParams({ format: fmt, ...(tab !== "all" ? { status: tab } : {}), ...(f.from ? { from_date: f.from } : {}), ...(f.to ? { to_date: f.to } : {}), ...(f.q ? { q: f.q } : {}) }).toString();
      const res = await fetch(`${API}/admin/withdrawals/export?${qs}`, { headers: { Authorization: `Bearer ${getToken()}` } });
      if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail || "Download failed");
      const count = Number(res.headers.get("X-Row-Count") || 0);
      const blob = await res.blob();
      const name = (res.headers.get("Content-Disposition") || "").split("filename=")[1] || `withdrawals.${fmt === "excel" ? "xlsx" : fmt}`;
      const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = name; a.click(); URL.revokeObjectURL(a.href);
      toast.success(`${count} request${count === 1 ? "" : "s"} downloaded (${fmt.toUpperCase()})`);
    } catch (e) { toast.error(String(e.message || "Download failed")); } finally { setBusy(""); }
  };

  const update = async (w, status, extra = {}) => {
    let note = "";
    if (status === "rejected") { note = window.prompt("Reason for rejection (optional):") || ""; }
    try { await api.patch(`/admin/withdrawals/${w.id}`, { status, admin_note: note, ...extra }); toast.success(`Marked ${status}`); setPaying(null); load(); if (["approved", "paid"].includes(status)) celebrate(`admin:${w.id}:${status}`); }
    catch (err) { toast.error(formatApiErrorDetail(err.response?.data?.detail)); }
  };

  return (
    <DashboardLayout nav={adminNav} title="Withdrawal Requests">
      <DateFilterBar f={f} setF={setF} testId="wd-filter" />
      <div className="mb-4 flex flex-wrap items-center gap-2" data-testid="wd-export-bar">
        <span className="text-xs font-semibold text-slate-500">Download {f.from || f.to || f.q || tab !== "all" ? "filtered" : "all"} requests:</span>
        {[["pdf", FileText, "PDF"], ["excel", FileSpreadsheet, "Excel"], ["csv", Download, "CSV"]].map(([fmt, I, l]) => (
          <button key={fmt} type="button" onClick={() => exportList(fmt)} disabled={!!busy} data-testid={`wd-export-${fmt}`} className="inline-flex items-center gap-1.5 rounded-full bg-slate-900 px-3.5 py-1.5 text-xs font-bold text-white hover:brightness-125 disabled:opacity-60">{busy === fmt ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <I className="h-3.5 w-3.5" />} {l}</button>
        ))}
        <button type="button" onClick={() => setPrivacy((v) => !v)} data-testid="wd-privacy-toggle" aria-pressed={privacy}
          className={`ml-auto inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs font-bold transition-colors ${privacy ? "bg-violet-600 text-white hover:bg-violet-700" : "border border-slate-300 bg-white text-slate-700 hover:bg-slate-50"}`}>
          {privacy ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />} {privacy ? "Privacy mode ON" : "Privacy mode (for screenshots)"}
        </button>
      </div>
      {summary && (
        <div className="mb-4 grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6" data-testid="wd-summary">
          <div className="rounded-xl border border-slate-200 bg-white px-3 py-2"><div className="text-[10px] font-bold uppercase tracking-wider text-slate-500">Total Requests</div><div className="font-mono text-lg font-extrabold text-slate-900" data-testid="wd-sum-total">{summary.total}</div></div>
          <div className="rounded-xl border border-slate-200 bg-white px-3 py-2"><div className="text-[10px] font-bold uppercase tracking-wider text-slate-500">Total Amount</div><div className="font-mono text-lg font-extrabold text-slate-900" data-testid="wd-sum-amount">₹{summary.amount.toLocaleString("en-IN")}</div></div>
          {["pending", "approved", "paid", "rejected"].map((s) => <button key={s} type="button" onClick={() => setTab(s)} className={`rounded-xl border px-3 py-2 text-left ${STATUS[s]}`} data-testid={`wd-sum-${s}`}><div className="text-[10px] font-bold uppercase tracking-wider opacity-80">{s}</div><div className="font-mono text-lg font-extrabold">{summary[s]}</div></button>)}
        </div>
      )}
      <div className="mb-6 flex flex-wrap gap-2">
        {TABS.map((t) => (
          <button key={t} onClick={() => setTab(t)} data-testid={`wd-tab-${t}`}
            className={`rounded-full px-4 py-1.5 text-sm font-semibold capitalize transition-colors ${tab === t ? "bg-red-600 text-white" : "bg-white border border-slate-200 text-slate-600 hover:bg-slate-50"}`}>{t}</button>
        ))}
      </div>

      <div className="space-y-3">
        {list.length === 0 ? <p className="py-12 text-center text-slate-500" data-testid="wd-empty">{f.from || f.to || f.q ? "No requests match this filter." : "No requests."}</p> : list.map((w) => (
          <div key={w.id} data-testid={`wd-row-${w.id}`} className={`flex flex-col gap-3 rounded-2xl border bg-white p-4 sm:flex-row sm:items-start sm:justify-between sm:gap-4 sm:p-5 ${highlight === w.id ? "border-amber-400 ring-2 ring-amber-300 shadow-lg" : "border-slate-200"}`}>
            <div className="min-w-0 flex-1">
              {highlight === w.id && <div className="mb-1 inline-block rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-amber-800" data-testid="wd-highlighted">From email alert</div>}
              <div className="flex flex-wrap items-center gap-2">
                <span className="flex items-center font-mono text-2xl font-extrabold text-slate-900 sm:text-lg" data-testid={`wd-amount-${w.id}`}><IndianRupee className="h-5 w-5 sm:h-4 sm:w-4" />{Number(w.amount).toLocaleString("en-IN")}</span>
                <span className={`rounded-full border px-2 py-0.5 text-xs font-bold capitalize ${STATUS[w.status]}`}>{w.status}</span>
              </div>
              <div className="text-sm font-semibold text-slate-700">{privacy ? maskName(w.user_name) : w.user_name} <span className="font-normal text-slate-400">· {privacy ? maskEmail(w.user_email) : w.user_email}</span></div>
              <div className="text-xs text-slate-500">Requested {(w.created_at || "").slice(0, 10)} · <span className="font-mono" data-testid={`wd-id-${w.id}`}>WD-{w.id.slice(0, 8)}</span></div>
              {w.admin_note && <div className="text-xs text-rose-500">Note: {w.admin_note}</div>}
              {w.status === "paid" && (w.proof_url || w.utr || w.proof_expired_at) && (
                <div className="mt-1 flex items-center gap-2 text-xs text-emerald-700">
                  <Receipt className="h-3.5 w-3.5" /> {w.utr && <span>UTR {w.utr}</span>}
                  {w.proof_url && <a href={fileUrl(w.proof_url)} target="_blank" rel="noreferrer" className="font-semibold underline" data-testid={`wd-proof-link-${w.id}`}>View proof</a>}{!w.proof_url && w.proof_expired_at && <span className="text-slate-400" data-testid={`wd-proof-expired-${w.id}`}>Screenshot auto-removed after 60 days</span>}
                </div>
              )}
              <PayoutDetails w={w} privacy={privacy} />
            </div>
            {can.edit && <div className="flex flex-wrap gap-2 border-t border-slate-100 pt-3 sm:shrink-0 sm:border-0 sm:pt-0" data-testid={`wd-actions-${w.id}`}>
              {w.status === "pending" && <button onClick={() => update(w, "approved")} data-testid={`wd-approve-${w.id}`} className="inline-flex items-center gap-1 rounded-full bg-sky-500 px-3 py-1.5 text-xs font-bold text-white"><Check className="h-3.5 w-3.5" /> Approve</button>}
              {(w.status === "pending" || w.status === "approved") && <button onClick={() => setPaying(w)} data-testid={`wd-paid-${w.id}`} className="inline-flex items-center gap-1 rounded-full bg-emerald-500 px-3 py-1.5 text-xs font-bold text-white"><Check className="h-3.5 w-3.5" /> Mark Paid</button>}
              {w.status !== "paid" && w.status !== "rejected" && <button onClick={() => update(w, "rejected")} data-testid={`wd-reject-${w.id}`} className="inline-flex items-center gap-1 rounded-full bg-rose-500 px-3 py-1.5 text-xs font-bold text-white"><X className="h-3.5 w-3.5" /> Reject</button>}
            </div>}
          </div>
        ))}
        <div className="rounded-2xl border border-slate-200 bg-white"><Pager {...pg} onChange={(p) => load(p)} testId="withdrawals-pager" /></div>
      </div>
      {paying && <MarkPaidDialog w={paying} onClose={() => setPaying(null)} onConfirm={(extra) => update(paying, "paid", extra)} />}
    </DashboardLayout>
  );
}

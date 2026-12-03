import { useEffect, useState } from "react";
import { DashboardLayout } from "../../components/DashboardLayout";
import { adminNav } from "./nav";
import api, { formatApiErrorDetail } from "../../lib/api";
import { toast } from "sonner";
import { PhoneLink } from "../../components/ContactLinks";
import { Loader2, UserX, Check, X } from "lucide-react";

const BADGE = { pending: "bg-amber-100 text-amber-800", approved: "bg-rose-100 text-rose-800", rejected: "bg-slate-200 text-slate-700", cancelled: "bg-slate-100 text-slate-500" };

export default function AdminAccountDeletions() {
  const [rows, setRows] = useState(null);
  const [busy, setBusy] = useState("");
  const load = () => api.get("/admin/account-deletions").then(({ data }) => setRows(data)).catch(() => setRows([]));
  useEffect(() => { load(); }, []);

  const decide = async (r, action) => {
    const note = action === "reject" ? window.prompt("Note for the customer (required):") : window.prompt("Internal note (optional):", "Deleted at the customer's request");
    if (action === "reject" && !note) return;
    if (note === null) return;
    setBusy(r.id);
    try { const { data } = await api.post(`/admin/account-deletions/${r.id}/${action}`, { note: note || "" }); toast.success(data.message || `Request ${action}ed`); await load(); }
    catch (err) { toast.error(formatApiErrorDetail(err.response?.data?.detail)); }
    finally { setBusy(""); }
  };

  const pending = rows?.filter((r) => r.status === "pending").length || 0;
  return (
    <DashboardLayout nav={adminNav} title="Account Deletion Requests">
      <p className="mb-4 text-sm text-slate-500">Customers can ask to delete their account from Profile or from <span className="font-mono">/delete-account</span> (Google Play requirement). Approving closes the account (login blocked, KYC & bank details removed); transactions are kept for records.{pending ? <span className="ml-2 rounded-full bg-amber-100 px-2 py-0.5 text-xs font-bold text-amber-800" data-testid="deletions-pending-count">{pending} pending</span> : null}</p>
      {!rows ? <Loader2 className="h-5 w-5 animate-spin text-slate-400" /> : !rows.length ? (
        <div className="rounded-2xl border border-dashed border-slate-300 p-10 text-center text-sm text-slate-500" data-testid="deletions-empty"><UserX className="mx-auto mb-2 h-8 w-8 text-slate-300" />No deletion requests yet.</div>
      ) : (
        <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-white" data-testid="deletions-table">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 text-left text-[11px] font-bold uppercase tracking-wider text-slate-500"><tr><th className="px-4 py-3">Customer</th><th className="px-4 py-3">Contact</th><th className="hidden px-4 py-3 md:table-cell">Reason</th><th className="px-4 py-3">Status</th><th className="px-4 py-3 text-right">Action</th></tr></thead>
            <tbody className="divide-y divide-slate-100">
              {rows.map((r) => (
                <tr key={r.id} data-testid={`deletion-row-${r.id}`}>
                  <td className="px-4 py-3"><div className="font-semibold text-slate-900">{r.name || <span className="text-slate-400">Unknown</span>}</div><div className="text-xs text-slate-500">{r.referral_code || (r.matched ? "" : "No matching account")} · {r.source === "app" ? "App" : "Website form"} · {new Date(r.created_at).toLocaleDateString("en-IN", { day: "2-digit", month: "short" })}</div></td>
                  <td className="px-4 py-3 text-xs"><div className="break-all">{r.email}</div><PhoneLink value={r.mobile} /></td>
                  <td className="hidden max-w-xs px-4 py-3 text-xs text-slate-600 md:table-cell">{r.reason || "—"}{r.note ? <div className="mt-1 text-slate-400">Note: {r.note}</div> : null}</td>
                  <td className="px-4 py-3"><span className={`rounded-full px-2 py-0.5 text-[10px] font-bold capitalize ${BADGE[r.status]}`} data-testid={`deletion-status-${r.id}`}>{r.status}</span></td>
                  <td className="px-4 py-3 text-right">
                    {r.status === "pending" && (
                      <div className="flex justify-end gap-1.5">
                        <button onClick={() => decide(r, "approve")} disabled={busy === r.id || !r.matched} title={r.matched ? "Close account" : "No matching account"} data-testid={`deletion-approve-${r.id}`} className="inline-flex items-center gap-1 rounded-full bg-rose-600 px-3 py-1.5 text-xs font-bold text-white hover:bg-rose-700 disabled:opacity-40"><Check className="h-3.5 w-3.5" /> Approve</button>
                        <button onClick={() => decide(r, "reject")} disabled={busy === r.id} data-testid={`deletion-reject-${r.id}`} className="inline-flex items-center gap-1 rounded-full border border-slate-300 px-3 py-1.5 text-xs font-bold text-slate-700 hover:bg-slate-50 disabled:opacity-40"><X className="h-3.5 w-3.5" /> Reject</button>
                      </div>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </DashboardLayout>
  );
}

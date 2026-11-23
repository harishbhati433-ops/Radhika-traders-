import { useEffect, useState } from "react";
import { DashboardLayout } from "../../components/DashboardLayout";
import { adminNav } from "./nav";
import api from "../../lib/api";
import { PhoneLink } from "../../components/ContactLinks";
import { CreditCard, Loader2 } from "lucide-react";

export default function AdminPanAttempts() {
  const [rows, setRows] = useState(null);
  useEffect(() => { api.get("/admin/pan-attempts").then(({ data }) => setRows(data)).catch(() => setRows([])); }, []);
  return (
    <DashboardLayout nav={adminNav} title="PAN Card Attempts">
      <p className="mb-4 text-sm text-slate-500">Everyone who tapped a PAN apply link (Instant e-PAN / NSDL) — from their customer panel or the homepage popup (name + mobile). Follow up to help them finish and join as a partner.</p>
      {!rows ? <Loader2 className="h-5 w-5 animate-spin text-slate-400" /> : !rows.length ? (
        <div className="rounded-2xl border border-dashed border-slate-300 p-10 text-center text-sm text-slate-500" data-testid="pan-attempts-empty"><CreditCard className="mx-auto mb-2 h-8 w-8 text-slate-300" />No PAN attempts yet.</div>
      ) : (
        <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white" data-testid="pan-attempts-table">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 text-left text-[11px] font-bold uppercase tracking-wider text-slate-500"><tr><th className="px-4 py-3">Name</th><th className="px-4 py-3">Mobile</th><th className="hidden px-4 py-3 sm:table-cell">Source</th><th className="hidden px-4 py-3 sm:table-cell">Tried</th><th className="px-4 py-3 text-right">Last</th></tr></thead>
            <tbody className="divide-y divide-slate-100">
              {rows.map((r) => (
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

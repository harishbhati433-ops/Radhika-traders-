import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { DashboardLayout } from "../../components/DashboardLayout";
import { customerNav } from "./nav";
import api, { fileUrl } from "../../lib/api";
import { useLivePoll } from "../../lib/useLivePoll";
import { LeadTimeline, ContactButtons } from "../../components/LeadTimeline";
import { CopyValue } from "../../components/CopyValue";
import { ArrowLeft, Loader2, IndianRupee } from "lucide-react";

export default function LeadDetail() {
  const { id } = useParams();
  const [d, setD] = useState(null);
  const [err, setErr] = useState("");
  useLivePoll(() => api.get(`/my-leads/${id}`, { noCache: true }).then(({ data }) => setD(data)).catch(() => setErr("Lead not found")), [id], 8000);

  return (
    <DashboardLayout nav={customerNav} title="Lead Status">
      <Link to="/app/my-leads" data-testid="lead-back" className="mb-4 inline-flex items-center gap-1 text-sm font-semibold text-slate-600 hover:text-slate-900"><ArrowLeft className="h-4 w-4" /> My Leads</Link>
      {err && <div className="rounded-2xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500" data-testid="lead-detail-error">{err}</div>}
      {!d && !err && <Loader2 className="h-6 w-6 animate-spin text-slate-400" />}
      {d && (
        <div className="mx-auto max-w-2xl space-y-4" data-testid="lead-detail-page">
          <div className="flex items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white p-4" data-testid="lead-customer-card">
            <div className="min-w-0">
              <div className="truncate font-display text-lg font-bold text-slate-900">{d.customer_name || "Customer"}</div>
              {d.mobile && <div className="text-sm text-slate-500">+91-{d.mobile}</div>}
              {d.email && <div className="truncate text-xs text-slate-400">{d.email}</div>}
            </div>
            <ContactButtons mobile={d.mobile} name={d.customer_name} testId="lead-customer" text={`Namaste ${d.customer_name || ""}, main Radhika Traders partner hoon. Aapke ${d.campaign_name} application ke baare mein baat karni thi.`} />
          </div>

          <div>
            <div className="mb-2 text-sm font-semibold text-slate-500">Lead Details</div>
            <div className="flex items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white p-4" data-testid="lead-campaign-card">
              <div className="min-w-0">
                <div className="truncate font-semibold text-slate-900">{d.campaign_name}</div>
                <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-500">
                  <span className="inline-flex items-center">Lead ID: <span className="ml-1 font-mono font-bold text-slate-700">{d.lead_id}</span><CopyValue value={d.lead_id} label="Lead ID" testId="lead-copy-id" /></span>
                  <span className="inline-flex items-center gap-0.5">Payout: <span className="inline-flex items-center font-bold text-emerald-600" data-testid="lead-payout"><IndianRupee className="h-3 w-3" />{Number(d.payout || 0).toLocaleString("en-IN")}</span></span>
                  <span className="rounded-full bg-slate-100 px-2 py-0.5 font-semibold text-slate-600">{d.campaign_type}</span>
                </div>
              </div>
              {d.logo_url ? <img src={fileUrl(d.logo_url)} alt={d.company} className="h-10 w-10 shrink-0 rounded-lg object-contain ring-1 ring-slate-200" /> : d.company ? <span className="shrink-0 text-xs font-bold text-slate-500">{d.company}</span> : null}
            </div>
          </div>

          <div>
            <div className="mb-2 flex items-center justify-between text-sm font-semibold text-slate-500"><span>Lead Status</span><span className="inline-flex items-center gap-1.5 text-[11px] font-bold text-emerald-600" data-testid="lead-live-indicator"><span className="rt-live-dot inline-block h-2 w-2 rounded-full bg-emerald-500" /> Live · auto-updates</span></div>
            <LeadTimeline data={d} />
          </div>

          {d.details?.length > 0 && (
            <details className="rounded-2xl border border-slate-200 bg-white p-4" data-testid="lead-submitted-details">
              <summary className="cursor-pointer text-sm font-semibold text-slate-700">Submitted details</summary>
              <div className="mt-3 grid gap-2 sm:grid-cols-2">
                {d.details.map((f) => (
                  <div key={f.key} className="flex items-center justify-between gap-2 rounded-lg bg-slate-50 px-3 py-2">
                    <div className="min-w-0"><div className="text-[11px] font-bold uppercase tracking-wider text-slate-500">{f.label}</div><div className="break-all text-sm font-semibold text-slate-800">{f.value}</div></div>
                    <CopyValue value={f.value} label={f.label} testId={`lead-copy-${f.key}`} />
                  </div>
                ))}
              </div>
            </details>
          )}
          <p className="text-center text-xs text-slate-400">Status is updated by Radhika Traders after confirmation from the partner. Questions? Use the WhatsApp button at the bottom-right.</p>
        </div>
      )}
    </DashboardLayout>
  );
}

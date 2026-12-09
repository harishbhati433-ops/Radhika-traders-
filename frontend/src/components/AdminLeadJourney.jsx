import { useState } from "react";
import api from "../lib/api";
import { useLivePoll } from "../lib/useLivePoll";
import { LeadTimeline, ContactButtons } from "./LeadTimeline";
import { Loader2 } from "lucide-react";

export function AdminLeadJourney({ leadId, refreshKey }) {
  const [d, setD] = useState(null);
  useLivePoll(() => api.get(`/admin/leads/${leadId}/journey`, { noCache: true }).then(({ data }) => setD(data)).catch(() => setD(false)), [leadId, refreshKey], 8000);
  if (d === false) return null;
  if (!d) return <div className="mt-4 flex items-center gap-2 text-xs text-slate-400"><Loader2 className="h-3.5 w-3.5 animate-spin" /> Loading journey…</div>;
  const p = d.partner || {};
  return (
    <div className="mt-4 grid gap-4 lg:grid-cols-[1fr_280px]" data-testid="admin-lead-journey">
      <div>
        <div className="mb-2 text-[11px] font-bold uppercase tracking-wider text-red-600">Lead Journey · {d.campaign_type}</div>
        <LeadTimeline data={d} compact />
      </div>
      <div className="space-y-3">
        <div className="rounded-xl border border-slate-200 p-3" data-testid="admin-contact-customer">
          <div className="text-[11px] font-bold uppercase tracking-wider text-slate-500">Contact customer</div>
          <div className="mt-1 flex items-center justify-between gap-2">
            <div className="min-w-0"><div className="truncate font-semibold text-slate-900">{d.customer_name || "—"}</div><div className="text-xs text-slate-500">{d.mobile ? `+91-${d.mobile}` : "No mobile"}</div></div>
            <ContactButtons size="sm" mobile={d.mobile} name={d.customer_name} testId="admin-customer" text={`Namaste ${d.customer_name || ""}, Radhika Traders se. Aapke ${d.campaign_name} application (${d.lead_id}) ke baare mein baat karni thi.`} />
          </div>
        </div>
        {p.id && (
          <div className="rounded-xl border border-slate-200 p-3" data-testid="admin-contact-partner">
            <div className="text-[11px] font-bold uppercase tracking-wider text-slate-500">Contact referring partner</div>
            <div className="mt-1 flex items-center justify-between gap-2">
              <div className="min-w-0"><div className="truncate font-semibold text-slate-900">{p.name || "—"}</div><div className="font-mono text-xs text-slate-500">{p.ref_code}{p.mobile ? ` · +91-${p.mobile}` : ""}</div></div>
              <ContactButtons size="sm" mobile={p.mobile} name={p.name} testId="admin-partner" text={`Namaste ${p.name || ""}, Radhika Traders se. Aapke lead ${d.lead_id} (${d.customer_name}, ${d.campaign_name}) ke baare mein update hai.`} />
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

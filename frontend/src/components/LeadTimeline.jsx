import { CheckCircle2, Circle, XCircle, Clock, Copy as CopyIcon } from "lucide-react";
import { Phone, MessageCircle } from "lucide-react";

export const fmtAt = (iso) => iso ? new Date(iso).toLocaleString("en-IN", { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" }) : "";

const SUMMARY = {
  success: { bar: "bg-emerald-500", title: "text-emerald-700" },
  in_progress: { bar: "bg-amber-400", title: "text-amber-700" },
  rejected: { bar: "bg-rose-500", title: "text-rose-700" },
  duplicate: { bar: "bg-violet-500", title: "text-violet-700" },
};

export function ContactButtons({ mobile, name, text, size = "md", testId = "contact" }) {
  if (!mobile) return null;
  const digits = String(mobile).replace(/\D/g, "").slice(-10);
  const cls = size === "sm" ? "h-8 w-8" : "h-10 w-10";
  const msg = encodeURIComponent(text || `Namaste ${name || ""}, Radhika Traders se. Aapke application ke baare mein baat karni thi.`);
  return (
    <div className="flex shrink-0 items-center gap-2">
      <a href={`tel:+91${digits}`} data-testid={`${testId}-call`} aria-label="Call" className={`${cls} inline-flex items-center justify-center rounded-full bg-sky-600 text-white shadow-sm hover:bg-sky-700`}><Phone className="h-4 w-4" /></a>
      <a href={`https://wa.me/91${digits}?text=${msg}`} target="_blank" rel="noreferrer" data-testid={`${testId}-whatsapp`} aria-label="WhatsApp" className={`${cls} inline-flex items-center justify-center rounded-full bg-emerald-500 text-white shadow-sm hover:bg-emerald-600`}><MessageCircle className="h-4 w-4" /></a>
    </div>
  );
}

export function LeadTimeline({ data, compact = false }) {
  const s = data.summary || {};
  const tone = SUMMARY[s.state] || SUMMARY.in_progress;
  return (
    <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white" data-testid="lead-timeline">
      <div className="relative px-5 py-4">
        <span className={`absolute inset-y-0 left-0 w-1.5 ${tone.bar}`} />
        <div className={`font-display text-xl font-extrabold ${tone.title}`} data-testid="lead-summary-title">{s.title}</div>
        <div className="mt-0.5 text-sm text-slate-500" data-testid="lead-summary-subtitle">{s.subtitle}</div>
        {s.state === "success" && data.paid_total > 0 && <div className="mt-2 inline-flex items-center rounded-full bg-emerald-50 px-3 py-1 text-xs font-bold text-emerald-700" data-testid="lead-paid-total">₹{Number(data.paid_total).toLocaleString("en-IN")} credited to wallet</div>}
      </div>
      <ol className="border-t border-slate-100 px-5 py-4" data-testid="lead-steps">
        {(data.steps || []).map((st, i) => {
          const last = i === data.steps.length - 1;
          const next = data.steps[i + 1];
          const Icon = st.state === "danger" ? XCircle : st.state === "done" ? CheckCircle2 : st.state === "current" ? Clock : Circle;
          const col = st.state === "danger" ? "text-rose-500" : st.state === "done" ? "text-emerald-500" : st.state === "current" ? "text-amber-500" : "text-slate-300";
          const flowing = st.state === "done" && next?.state === "current";
          const line = flowing ? "rt-track-flow" : st.state === "upcoming" || next?.state === "upcoming" ? "border-l-2 border-dashed border-slate-300" : st.state === "danger" ? "border-l-2 border-rose-300" : "border-l-2 border-emerald-400";
          return (
            <li key={st.key + i} className="relative flex gap-4" data-testid={`lead-step-${st.key}`} data-state={st.state}>
              <div className="flex flex-col items-center">
                <span className={`relative inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-full ${st.state === "current" ? "rt-step-live" : ""}`}>
                  <Icon className={`h-6 w-6 ${col}`} fill={st.state === "done" || st.state === "danger" ? "currentColor" : "none"} stroke={st.state === "done" || st.state === "danger" ? "#fff" : "currentColor"} />
                </span>
                {!last && <span className={`my-1 flex-1 ${flowing ? "w-1" : "w-0"} ${line}`} style={{ minHeight: compact ? 24 : 40 }} />}
              </div>
              <div className={`${last ? "" : "pb-5"} min-w-0 flex-1`}>
                <div className={`font-semibold ${st.state === "upcoming" ? "text-slate-400" : "text-slate-900"}`}>{st.title}{st.state === "current" && <span className="ml-2 rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-amber-700" data-testid="lead-step-live-badge">Live</span>}</div>
                {st.at ? <div className="text-xs text-slate-500">{fmtAt(st.at)}</div> : <div className="text-xs italic text-slate-400">{st.state === "current" ? "Pending" : "Upcoming"}</div>}
                {!compact && <div className={`mt-1 text-sm ${st.state === "upcoming" ? "text-slate-400" : "text-slate-600"}`}>{st.hint}</div>}
              </div>
            </li>
          );
        })}
      </ol>
    </div>
  );
}

export function CopyChip({ value, label }) {
  if (!value) return null;
  return <button type="button" onClick={() => navigator.clipboard?.writeText(value)} title={`Copy ${label}`} className="ml-1 rounded p-0.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"><CopyIcon className="h-3 w-3" /></button>;
}

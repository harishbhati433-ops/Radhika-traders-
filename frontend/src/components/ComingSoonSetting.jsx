import { useEffect, useState } from "react";
import api, { formatApiErrorDetail } from "../lib/api";
import { toast } from "sonner";
import { Eye, EyeOff, Loader2, Hourglass } from "lucide-react";
import { COMING_SOON, setComingSoonFlags } from "../lib/comingSoon";

export function ComingSoonSetting() {
  const [s, setS] = useState(null);
  const [busy, setBusy] = useState("");
  useEffect(() => { api.get("/settings/public").then(({ data }) => setS(data)); }, []);

  const flip = async (c) => {
    setBusy(c.key);
    try {
      const { data } = await api.put("/admin/settings", { [c.key]: !s[c.key] });
      setS(data); setComingSoonFlags(data);
      toast.success(`${c.label} ${data[c.key] ? "is now VISIBLE" : "is now HIDDEN"} in customer panel`);
    } catch (err) { toast.error(formatApiErrorDetail(err.response?.data?.detail)); }
    finally { setBusy(""); }
  };

  if (!s) return null;
  return (
    <div className="rounded-2xl border border-orange-200 bg-orange-50/60 p-5" data-testid="coming-soon-setting">
      <div className="flex items-center gap-3">
        <div className="rounded-xl bg-orange-500 p-2.5 text-white"><Hourglass className="h-5 w-5" /></div>
        <div>
          <div className="font-display font-bold text-slate-900">Coming Soon Services</div>
          <div className="text-xs text-slate-600">Show or hide the "Bill Payments & Recharges" and "Online Shopping" placeholders in the customer sidebar.</div>
        </div>
      </div>
      <div className="mt-4 grid gap-3 sm:grid-cols-2">
        {COMING_SOON.map((c) => {
          const on = s[c.key] !== false;
          const Icon = c.icon;
          return (
            <div key={c.key} className={`flex items-center justify-between gap-3 rounded-xl border bg-white p-3 ${on ? "border-emerald-200" : "border-slate-200"}`} data-testid={`coming-soon-row-${c.kind}`}>
              <div className="flex min-w-0 items-center gap-2.5">
                <Icon className={`h-5 w-5 shrink-0 ${on ? "text-emerald-600" : "text-slate-400"}`} />
                <div className="min-w-0">
                  <div className="truncate text-sm font-bold text-slate-900">{c.label}</div>
                  <div className={`text-[11px] font-bold ${on ? "text-emerald-700" : "text-slate-500"}`} data-testid={`coming-soon-status-${c.kind}`}>{on ? "Visible to customers" : "Hidden from customers"}</div>
                </div>
              </div>
              <button type="button" onClick={() => flip(c)} disabled={busy === c.key} data-testid={`coming-soon-toggle-${c.kind}`}
                className={`inline-flex shrink-0 items-center gap-1.5 rounded-full px-3.5 py-2 text-xs font-bold text-white disabled:opacity-60 ${on ? "bg-slate-700 hover:bg-slate-800" : "bg-emerald-600 hover:bg-emerald-700"}`}>
                {busy === c.key ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : on ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
                {on ? "Hide" : "Unhide"}
              </button>
            </div>
          );
        })}
      </div>
    </div>
  );
}

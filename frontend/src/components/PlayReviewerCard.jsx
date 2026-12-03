import { useEffect, useState } from "react";
import api, { formatApiErrorDetail } from "../lib/api";
import { toast } from "sonner";
import { Smartphone, Loader2, Copy, KeyRound } from "lucide-react";

export function PlayReviewerCard() {
  const [info, setInfo] = useState(null);
  const [cred, setCred] = useState(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => { api.get("/admin/play-reviewer").then(({ data }) => setInfo(data)).catch(() => setInfo({ exists: false })); }, []);

  const reset = async () => {
    if (!window.confirm(info?.exists ? "Reset the reviewer password? The old one stops working." : "Create the Google Play reviewer demo account?")) return;
    setBusy(true);
    try { const { data } = await api.post("/admin/play-reviewer"); setCred(data); setInfo({ ...info, exists: true, email: data.email }); toast.success("Reviewer login ready — copy it into Play Console → App access"); }
    catch (err) { toast.error(formatApiErrorDetail(err.response?.data?.detail)); }
    finally { setBusy(false); }
  };
  const copy = (t) => navigator.clipboard?.writeText(t).then(() => toast.success("Copied"));

  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-5" data-testid="play-reviewer-card">
      <div className="flex items-start gap-3">
        <div className="rounded-xl bg-emerald-50 p-2.5 text-emerald-700"><Smartphone className="h-5 w-5" /></div>
        <div className="flex-1">
          <div className="font-display font-bold text-slate-900">Google Play reviewer login</div>
          <p className="mt-1 text-xs text-slate-600">Demo customer account for Play Console → App content → <b>App access</b>. No KYC, no payouts. Password is shown only once — reset anytime.</p>
          <div className="mt-3 flex flex-wrap items-center gap-2 text-xs">
            <span className="rounded-full bg-slate-100 px-2.5 py-1 font-mono text-slate-700" data-testid="play-reviewer-email">{info?.email || "playstore.reviewer@radhikatraders.net"}</span>
            <span className={`rounded-full px-2.5 py-1 font-bold ${info?.exists ? "bg-emerald-100 text-emerald-800" : "bg-amber-100 text-amber-800"}`} data-testid="play-reviewer-status">{info === null ? "…" : info.exists ? "Active" : "Not created yet"}</span>
          </div>
          {cred && (
            <div className="mt-3 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm" data-testid="play-reviewer-cred">
              <div className="flex items-center justify-between gap-2"><span>Email: <b className="font-mono">{cred.email}</b></span><button onClick={() => copy(cred.email)} className="rounded-full p-1 hover:bg-white" aria-label="Copy email"><Copy className="h-4 w-4" /></button></div>
              <div className="mt-1 flex items-center justify-between gap-2"><span>Password: <b className="font-mono" data-testid="play-reviewer-password">{cred.password}</b></span><button onClick={() => copy(cred.password)} data-testid="play-reviewer-copy-password" className="rounded-full p-1 hover:bg-white" aria-label="Copy password"><Copy className="h-4 w-4" /></button></div>
              <p className="mt-2 text-xs text-emerald-800">Login URL for Play Console: https://www.radhikatraders.net/app/login</p>
            </div>
          )}
          <button onClick={reset} disabled={busy || info === null} data-testid="play-reviewer-reset" className="mt-3 inline-flex items-center gap-1.5 rounded-full bg-slate-900 px-4 py-2 text-xs font-bold text-white hover:bg-slate-800 disabled:opacity-60">{busy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <KeyRound className="h-3.5 w-3.5" />} {info?.exists ? "Reset password" : "Create reviewer account"}</button>
        </div>
      </div>
    </div>
  );
}

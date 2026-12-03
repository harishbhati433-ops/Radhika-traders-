import { useState } from "react";
import { Link } from "react-router-dom";
import { Logo } from "../components/Logo";
import api, { formatApiErrorDetail } from "../lib/api";
import { Input } from "../components/ui/input";
import { Label } from "../components/ui/label";
import { toast } from "sonner";
import { Loader2, CheckCircle2, Trash2 } from "lucide-react";

const STEPS = ["Open the Radhika Traders app or website and log in.", "Go to Profile → scroll to \"Delete my account\".", "Tap Request deletion and confirm.", "We verify the request and close the account within 7 working days. Pending payouts are settled first."];
const REMOVED = ["Profile (name, email, mobile, DOB, address, photo)", "KYC details (PAN, Aadhaar) and bank/UPI details", "Login access, trusted devices and push-notification tokens"];
const KEPT = ["Commission & transaction records required by Indian tax/accounting law (retained up to 8 years, then deleted or anonymised)", "Lead records already shared with partner banks/brokers (they hold them under their own policies)"];

export default function DeleteAccount() {
  const [f, setF] = useState({ email: "", mobile: "", reason: "" });
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState("");
  const submit = async (e) => {
    e.preventDefault(); setBusy(true);
    try { const { data } = await api.post("/account/delete-request/public", f); setDone(data.message); }
    catch (err) { toast.error(formatApiErrorDetail(err.response?.data?.detail)); }
    finally { setBusy(false); }
  };
  return (
    <div className="min-h-screen bg-slate-50 px-4 py-8">
      <div className="mx-auto max-w-3xl rounded-2xl border border-slate-200 bg-white p-6 sm:p-10" data-testid="delete-account-page">
        <div className="mb-6"><Link to="/"><Logo size="sm" /></Link></div>
        <h1 className="font-display text-2xl font-extrabold tracking-tight text-slate-950 sm:text-3xl">Delete your Radhika Traders account</h1>
        <p className="mt-2 text-sm text-slate-500">Radhika Traders (app package <span className="font-mono">net.radhikatraders.app</span>) — how to request deletion of your partner account and data.</p>
        <p className="mt-3 rounded-xl bg-amber-50 p-3 text-sm text-amber-900">हिंदी: अपना account हटाने के लिए ऐप में Profile → "Delete my account" दबाएँ, या नीचे form भरें। 7 कार्य-दिवसों में account बंद कर दिया जाता है।</p>

        <div className="mt-8 grid gap-6 md:grid-cols-2">
          <section>
            <h2 className="font-display text-base font-bold text-slate-900 md:text-lg">From the app (fastest)</h2>
            <ol className="mt-2 list-decimal space-y-1.5 pl-5 text-sm text-slate-700">{STEPS.map((s) => <li key={s}>{s}</li>)}</ol>
            <Link to="/app/profile" data-testid="delete-open-profile" className="mt-4 inline-block rounded-full bg-slate-900 px-5 py-2 text-sm font-bold text-white hover:bg-slate-800">Open my Profile</Link>
          </section>
          <section>
            <h2 className="font-display text-base font-bold text-slate-900 md:text-lg">What gets deleted</h2>
            <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-slate-700">{REMOVED.map((s) => <li key={s}>{s}</li>)}</ul>
            <h3 className="mt-4 text-sm font-bold text-slate-900">What we must keep (by law)</h3>
            <ul className="mt-1 list-disc space-y-1 pl-5 text-sm text-slate-600">{KEPT.map((s) => <li key={s}>{s}</li>)}</ul>
          </section>
        </div>

        <section className="mt-10 rounded-2xl border border-rose-200 bg-rose-50/60 p-5" data-testid="delete-public-form">
          <h2 className="flex items-center gap-2 font-display text-base font-bold text-slate-900 md:text-lg"><Trash2 className="h-5 w-5 text-rose-600" /> Can't log in? Request deletion here</h2>
          {done ? (
            <div className="mt-4 flex items-start gap-2 rounded-xl bg-white p-4 text-sm text-emerald-800" data-testid="delete-public-success"><CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-emerald-600" /> {done}</div>
          ) : (
            <form onSubmit={submit} className="mt-4 grid gap-4 sm:grid-cols-2">
              <div><Label>Registered email</Label><Input data-testid="delete-public-email" type="email" required value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} className="mt-1.5 bg-white" /></div>
              <div><Label>Registered mobile</Label><Input data-testid="delete-public-mobile" inputMode="numeric" required value={f.mobile} onChange={(e) => setF({ ...f, mobile: e.target.value })} className="mt-1.5 bg-white" placeholder="10-digit" /></div>
              <div className="sm:col-span-2"><Label>Reason (optional)</Label><Input data-testid="delete-public-reason" value={f.reason} onChange={(e) => setF({ ...f, reason: e.target.value })} className="mt-1.5 bg-white" maxLength={500} /></div>
              <button type="submit" disabled={busy} data-testid="delete-public-submit" className="inline-flex items-center justify-center gap-2 rounded-full bg-rose-600 px-6 py-2.5 text-sm font-bold text-white hover:bg-rose-700 disabled:opacity-60 sm:col-span-2 sm:justify-self-start">{busy && <Loader2 className="h-4 w-4 animate-spin" />} Submit deletion request</button>
            </form>
          )}
        </section>
        <div className="mt-8 flex gap-3"><Link to="/privacy" className="rounded-full border border-slate-300 px-5 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50">Privacy Policy</Link><Link to="/" className="rounded-full border border-slate-300 px-5 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50">Home</Link></div>
      </div>
    </div>
  );
}

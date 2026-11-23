import { useState } from "react";
import { Link } from "react-router-dom";
import { Loader2, ExternalLink, ShieldCheck, UserPlus } from "lucide-react";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from "./ui/dialog";
import { Input } from "./ui/input";
import { Label } from "./ui/label";
import api, { formatApiErrorDetail } from "../lib/api";
import { toast } from "sonner";

const KEY = "rt_pan_guest";
const saved = () => { try { return JSON.parse(localStorage.getItem(KEY) || "{}"); } catch { return {}; } };

// Homepage PAN popup: name + mobile (no password/OTP) -> lead saved -> official portal opens
export function PanLeadDialog({ link, onClose }) {
  const s = saved();
  const [name, setName] = useState(s.name || "");
  const [mobile, setMobile] = useState(s.mobile || "");
  const [busy, setBusy] = useState(false);
  const open = !!link;

  const submit = async (e) => {
    e.preventDefault();
    const m = mobile.replace(/\D/g, "").slice(-10);
    if (name.trim().length < 2) return toast.error("कृपया अपना नाम लिखें");
    if (!/^[6-9]\d{9}$/.test(m)) return toast.error("सही 10 अंकों का mobile नंबर डालें");
    setBusy(true);
    try {
      await api.post("/pan/click/public", { provider: link.key, name: name.trim(), mobile: m });
      try { localStorage.setItem(KEY, JSON.stringify({ name: name.trim(), mobile: m })); } catch {}
      window.open(link.url, "_blank", "noopener");
      toast.success("धन्यवाद! सरकारी portal नई टैब में खुल गया है।");
      onClose();
    } catch (err) { toast.error(formatApiErrorDetail(err.response?.data?.detail)); }
    finally { setBusy(false); }
  };

  return (
    <Dialog open={open} onOpenChange={(v) => !v && onClose()}>
      <DialogContent className="max-w-md rounded-3xl p-0 overflow-hidden" data-testid="pan-lead-dialog">
        <div className="bg-gradient-to-br from-emerald-600 to-emerald-800 px-6 py-5 text-white">
          <DialogHeader>
            <DialogTitle className="font-display text-xl font-extrabold text-white">{link?.label}</DialogTitle>
            <DialogDescription className="text-emerald-50">आगे बढ़ने से पहले बस अपना नाम और mobile नंबर बताएँ — ताकि ज़रूरत पड़ने पर Radhika Traders की टीम आपकी मदद कर सके।</DialogDescription>
          </DialogHeader>
        </div>
        <form onSubmit={submit} className="space-y-4 px-6 py-5">
          <div>
            <Label htmlFor="pan-lead-name">आपका नाम</Label>
            <Input id="pan-lead-name" data-testid="pan-lead-name" value={name} onChange={(e) => setName(e.target.value)} maxLength={80} required placeholder="जैसे: Rahul Sharma" className="mt-1.5" autoFocus />
          </div>
          <div>
            <Label htmlFor="pan-lead-mobile">Mobile नंबर</Label>
            <Input id="pan-lead-mobile" data-testid="pan-lead-mobile" inputMode="numeric" value={mobile} onChange={(e) => setMobile(e.target.value.replace(/\D/g, "").slice(0, 10))} required placeholder="10 अंकों का नंबर" className="mt-1.5 font-mono tracking-wider" />
          </div>
          <button type="submit" disabled={busy} data-testid="pan-lead-submit" className="rt-gradient-btn inline-flex w-full items-center justify-center gap-2 rounded-full py-3 text-sm font-bold disabled:opacity-60">
            {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <ExternalLink className="h-4 w-4" />} आगे बढ़ें — Official Portal खोलें
          </button>
          <p className="flex items-start gap-1.5 text-[11px] text-slate-500"><ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600" /> कोई OTP या password नहीं। आपकी जानकारी सिर्फ़ Radhika Traders के पास सुरक्षित रहती है।</p>
          <Link to="/app/signup" onClick={onClose} data-testid="pan-lead-signup-cta" className="flex items-center justify-between rounded-2xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs font-semibold text-amber-900 hover:bg-amber-100">
            <span className="flex items-center gap-2"><UserPlus className="h-4 w-4 text-amber-600" /> Radhika Traders पर <b>Free account</b> बनाएँ और कमाना शुरू करें</span><span>→</span>
          </Link>
        </form>
      </DialogContent>
    </Dialog>
  );
}

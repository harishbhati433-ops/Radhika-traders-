import { useState, useEffect } from "react";
import { useNavigate, Link, useSearchParams } from "react-router-dom";
import { getDeviceFingerprint, getDeviceId } from "../../lib/device";
import { AuthShell } from "../../components/AuthShell";
import { Input } from "../../components/ui/input";
import { Label } from "../../components/ui/label";
import api, { formatApiErrorDetail } from "../../lib/api";
import { useAuth } from "../../context/AuthContext";
import { toast } from "sonner";
import { Loader2, ShieldCheck, Gift } from "lucide-react";
import { PasswordInput } from "../../components/PasswordInput";
import { TermsConsent } from "../../components/TermsConsent";
import { PARTNER_TERMS_VERSION } from "../../components/PartnerTerms";
import { EbookSignupBanner } from "../../components/EbookSignupBanner";

export default function Signup() {
  const [step, setStep] = useState(1);
  const [params] = useSearchParams();
  const referredBy = (params.get("ref") || localStorage.getItem("rt_ref") || "").toUpperCase();
  if (params.get("ref")) localStorage.setItem("rt_ref", params.get("ref").toUpperCase());
  const [signupBonus, setSignupBonus] = useState(0);
  const [bonusRule, setBonusRule] = useState("");
  useEffect(() => { api.get("/settings/public").then(({ data }) => { setSignupBonus(data.signup_bonus); setBonusRule(data.reward_rules?.signup_rule_en || ""); }).catch(() => {}); }, []);
  const [form, setForm] = useState({ name: "", email: "", mobile: "", password: "", address: "" });
  const [pin, setPin] = useState({ pin: "", confirm: "" });
  const [otp, setOtp] = useState("");
  const [loading, setLoading] = useState(false);
  const { loginWithToken } = useAuth();
  const nav = useNavigate();

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  const [agreed, setAgreed] = useState(false);

  const requestOtp = async (e) => {
    e.preventDefault();
    if (!agreed) { toast.error("कृपया Partner Declaration & Terms का checkbox tick करें"); return; }
    if (pin.pin && !/^\d{4,6}$/.test(pin.pin)) { toast.error("Transaction PIN 4–6 अंकों का होना चाहिए"); return; }
    if (pin.pin && pin.pin !== pin.confirm) { toast.error("Transaction PIN और Confirm PIN एक जैसे नहीं हैं"); return; }
    if (pin.pin && pin.pin === form.password) { toast.error("Transaction PIN login password से अलग रखें"); return; }
    setLoading(true);
    try {
      await api.post("/auth/register", { ...form, transaction_pin: pin.pin, referred_by: referredBy, accepted_terms: true, terms_version: PARTNER_TERMS_VERSION, device_fp: getDeviceFingerprint(), device_id: getDeviceId() });
      toast.success("OTP sent to your email");
      setStep(2);
    } catch (err) {
      toast.error(formatApiErrorDetail(err.response?.data?.detail) || "Signup failed");
    } finally { setLoading(false); }
  };

  const verify = async (e) => {
    e.preventDefault();
    setLoading(true);
    try {
      const { data } = await api.post("/auth/verify-otp", { email: form.email, code: otp });
      sessionStorage.setItem("rt_just_signed_up", data.user.id);
      loginWithToken(data.token, data.user);
      nav("/app/dashboard");
    } catch (err) {
      toast.error(formatApiErrorDetail(err.response?.data?.detail) || "Verification failed");
    } finally { setLoading(false); }
  };

  const resend = async () => {
    try { await api.post("/auth/resend-otp", { email: form.email, purpose: "signup" }); toast.success("A new OTP has been sent to your email"); }
    catch (err) { toast.error(formatApiErrorDetail(err.response?.data?.detail) || "Could not resend OTP. Please try again in a minute."); }
  };

  return (
    <AuthShell title={step === 1 ? "Create your account" : "Verify your email"}
      subtitle={step === 1 ? (referredBy ? `Invited by partner ${referredBy} · Zero investment, free to join` : "Start earning with Radhika Traders — zero investment") : `Enter the 6-digit code sent to ${form.email}`}>
      {step === 1 ? (
        <form onSubmit={requestOtp} className="space-y-3.5">
          <EbookSignupBanner />
          {signupBonus > 0 && (
            <div className="flex items-start gap-3 rounded-xl border border-violet-200 bg-violet-50 p-3" data-testid="signup-bonus-banner">
              <div className="rounded-lg bg-violet-500 p-2 text-white"><Gift className="h-4 w-4" /></div>
              <div className="text-sm">
                <div className="font-bold text-violet-900">You get ₹{signupBonus} signup bonus! 🎁</div>
                <div className="text-xs text-violet-700" data-testid="signup-bonus-rule">{bonusRule || "Kept in your Bonus Wallet and released to your Main Wallet via Scratch Cards on approved leads."}</div>
              </div>
            </div>
          )}
          <div><Label>Full Name</Label><Input data-testid="signup-name" required value={form.name} onChange={set("name")} className="mt-1.5" placeholder="Your name" /></div>
          <div><Label>Email</Label><Input data-testid="signup-email" type="email" required value={form.email} onChange={set("email")} className="mt-1.5" placeholder="you@example.com" /></div>
          <div><Label>Mobile</Label><Input data-testid="signup-mobile" required value={form.mobile} onChange={set("mobile")} className="mt-1.5" placeholder="10-digit mobile" /></div>
          <div><Label>Password</Label><PasswordInput data-testid="signup-password" required value={form.password} onChange={set("password")} className="mt-1.5" placeholder="Create a password" /></div>
          <div className="rounded-xl border border-amber-200 bg-amber-50/60 p-3" data-testid="signup-txn-pin-box">
            <div className="flex items-center justify-between gap-2"><Label className="text-amber-900">Transaction PIN <span className="font-normal text-amber-700">(optional · for withdrawals)</span></Label><span className="rounded-full bg-white px-2 py-0.5 text-[10px] font-bold text-amber-700">4–6 digits</span></div>
            <p className="mt-1 text-[11px] text-amber-800">Set it now so your first withdrawal is instant. You can also set or reset it later in Profile → Security.</p>
            <div className="mt-2 grid grid-cols-2 gap-2">
              <PasswordInput data-testid="signup-txn-pin" inputMode="numeric" maxLength={6} value={pin.pin} onChange={(e) => setPin({ ...pin, pin: e.target.value.replace(/\D/g, "").slice(0, 6) })} className="font-mono tracking-widest" placeholder="PIN" />
              <PasswordInput data-testid="signup-txn-pin-confirm" inputMode="numeric" maxLength={6} value={pin.confirm} onChange={(e) => setPin({ ...pin, confirm: e.target.value.replace(/\D/g, "").slice(0, 6) })} className="font-mono tracking-widest" placeholder="Confirm PIN" />
            </div>
            {pin.pin && pin.confirm && pin.pin !== pin.confirm && <p className="mt-1 text-[11px] font-semibold text-rose-600" data-testid="signup-txn-pin-mismatch">PINs do not match</p>}
          </div>
          <TermsConsent checked={agreed} onChange={setAgreed} />
          <button type="submit" data-testid="signup-submit" disabled={loading || !agreed} className="rt-gradient-btn flex w-full items-center justify-center gap-2 rounded-full py-2.5 text-sm font-bold disabled:opacity-60">
            {loading && <Loader2 className="h-4 w-4 animate-spin" />} Send OTP
          </button>
        </form>
      ) : (
        <form onSubmit={verify} className="space-y-4">
          <div className="flex items-center gap-2 rounded-xl bg-emerald-50 p-3 text-sm text-emerald-700"><ShieldCheck className="h-4 w-4" /> Check your inbox for the code.</div>
          <Input data-testid="signup-otp" required value={otp} onChange={(e) => setOtp(e.target.value)} maxLength={6}
            className="text-center text-2xl font-bold tracking-[0.5em]" placeholder="______" />
          <button type="submit" data-testid="signup-verify" disabled={loading} className="rt-gradient-btn flex w-full items-center justify-center gap-2 rounded-full py-2.5 text-sm font-bold disabled:opacity-60">
            {loading && <Loader2 className="h-4 w-4 animate-spin" />} Verify & Continue
          </button>
          <div className="flex justify-between text-xs">
            <button type="button" onClick={() => setStep(1)} className="font-semibold text-slate-500 hover:underline">← Edit details</button>
            <button type="button" onClick={resend} data-testid="signup-resend" className="font-semibold text-red-600 hover:underline">Resend OTP</button>
          </div>
        </form>
      )}
      <p className="mt-6 text-center text-sm text-slate-500">
        Already have an account? <Link to="/app/login" className="font-semibold text-red-600 hover:underline">Login</Link>
      </p>
    </AuthShell>
  );
}

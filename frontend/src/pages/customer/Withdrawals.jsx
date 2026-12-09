import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { DashboardLayout } from "../../components/DashboardLayout";
import { customerNav } from "./nav";
import api, { formatApiErrorDetail, fileUrl } from "../../lib/api";
import { useAuth } from "../../context/AuthContext";
import { Input } from "../../components/ui/input";
import { Label } from "../../components/ui/label";
import { toast } from "sonner";
import { Loader2, Receipt, PauseCircle } from "lucide-react";
import { PasswordInput } from "../../components/PasswordInput";
import { useLivePoll } from "../../lib/useLivePoll";
import { useWithdrawalCelebration, celebrate } from "../../components/Celebration";
import { useT } from "../../lib/i18n";

const STATUS = {
  pending: "bg-amber-50 text-amber-700 border-amber-200",
  approved: "bg-sky-50 text-sky-700 border-sky-200",
  paid: "bg-emerald-50 text-emerald-700 border-emerald-200",
  rejected: "bg-rose-50 text-rose-700 border-rose-200",
};

export default function Withdrawals() {
  const { user } = useAuth();
  const t = useT();
  const [params] = useSearchParams();
  const highlight = params.get("highlight");
  const [wallet, setWallet] = useState(null);
  const [list, setList] = useState([]);
  const [amount, setAmount] = useState("");
  const [method, setMethod] = useState("UPI");
  const [details, setDetails] = useState("");
  const [txnPin, setTxnPin] = useState("");
  const [loading, setLoading] = useState(false);
  const [minWd, setMinWd] = useState(100);
  const [wdOpen, setWdOpen] = useState({ enabled: true, message: "" });

  const load = () => {
    api.get("/wallet").then(({ data }) => setWallet(data));
    api.get("/withdrawals").then(({ data }) => setList(data));
    api.get("/settings/public").then(({ data }) => { setMinWd(data.min_withdrawal); setWdOpen({ enabled: data.withdrawals_open, message: data.withdrawals_open ? "" : (data.withdrawals_enabled ? data.withdrawals_closed_reason : data.withdrawals_paused_message) }); }).catch(() => {});
  };
  useLivePoll(load, [], 60000);
  useWithdrawalCelebration(list, user?.id);

  const kycDone = user?.kyc?.status === "verified";
  const kycState = user?.kyc?.status;
  const bank = user?.bank || {};
  const saved = method === "UPI" ? bank.upi : bank.bank_account;
  useEffect(() => { setDetails(saved || ""); }, [method, saved]);

  const submit = async (e) => {
    e.preventDefault();
    setLoading(true);
    try {
      const { data: created } = await api.post("/withdrawals", { amount: parseFloat(amount), method, details, transaction_password: txnPin });
      celebrate(`request:${user?.id}:${created?.id || Date.now()}`);
      toast.success("🎉 Congratulations! Your withdrawal request is submitted", { description: `₹${amount} will be transferred to your ${method} within 24–48 hours.`, duration: 6000 });
      setAmount(""); setDetails(""); setTxnPin("");
      load();
    } catch (err) {
      toast.error(formatApiErrorDetail(err.response?.data?.detail) || "Request failed");
    } finally { setLoading(false); }
  };

  return (
    <DashboardLayout nav={customerNav} title="Withdrawals">
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-6">
          <h2 className="font-display text-lg font-bold text-slate-900">{t("Request Withdrawal")}</h2>
          <p className="mt-1 text-sm text-slate-500">{t("Available:")} <span className="font-mono font-bold text-emerald-600">₹{wallet?.balance ?? "…"}</span> · {t("Min")} <span data-testid="withdraw-min">₹{minWd}</span></p>

          {!wdOpen.enabled ? (
            <div className="mt-4 flex items-start gap-3 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800" data-testid="withdraw-paused-notice">
              <PauseCircle className="mt-0.5 h-5 w-5 shrink-0 text-rose-600" />
              <div><div className="font-bold">{t("Withdrawals closed right now")}</div><div className="mt-0.5 text-xs">{wdOpen.message}</div></div>
            </div>
          ) : !kycDone ? (
            <div className="mt-4 rounded-xl border border-amber-300/50 bg-amber-50 p-4 text-sm text-amber-800" data-testid="withdraw-kyc-warning">
              {kycState === "pending" ? t("Your KYC is under review by Radhika Traders. Withdrawals will be enabled once verified.")
                : kycState === "rejected" ? <>Your KYC was rejected. Please <Link to="/app/profile" className="font-bold underline">re-submit your KYC</Link>.</>
                : kycState === "deactivated" ? "Your KYC has been deactivated. Please contact support."
                : <>Complete your <Link to="/app/profile" className="font-bold underline">KYC</Link> to enable withdrawals.</>}
            </div>
          ) : (
            <form onSubmit={submit} className="mt-4 space-y-4">
              <div><Label>{t("Amount (₹)")}</Label><Input data-testid="withdraw-amount" type="number" min={minWd} required value={amount} onChange={(e) => setAmount(e.target.value)} className="mt-1.5" /></div>
              <div>
                <Label>{t("Payment Method")}</Label>
                <select data-testid="withdraw-method" value={method} onChange={(e) => setMethod(e.target.value)} className="mt-1.5 w-full rounded-lg border border-slate-200 px-3 py-2 text-sm">
                  <option value="UPI">UPI</option><option value="Bank Transfer">{t("Bank Transfer")}</option>
                </select>
              </div>
              <div>
                <Label>{method === "UPI" ? t("UPI ID") : t("Bank Account Number")}</Label>
                <Input data-testid="withdraw-details" required value={details} onChange={(e) => setDetails(e.target.value)} className="mt-1.5" placeholder={method === "UPI" ? "yourname@upi" : "Account number"} />
                {method === "Bank Transfer" && bank.ifsc && <p className="mt-1 text-xs text-slate-500">Holder: <b>{bank.account_holder}</b> · IFSC: <b>{bank.ifsc}</b> (from your KYC)</p>}
                {method === "UPI" && !bank.upi && <p className="mt-1 text-xs text-amber-700">Tip: add your UPI ID in <Link to="/app/profile" className="underline">Profile & KYC</Link> to auto-fill next time.</p>}
              </div>
              <div>
                <Label>{t("Transaction Password (PIN)")}</Label>
                <PasswordInput data-testid="withdraw-txn-pin" inputMode="numeric" required maxLength={6} value={txnPin} onChange={(e) => setTxnPin(e.target.value.replace(/\D/g, ""))} className="mt-1.5 font-mono tracking-widest" placeholder="••••" />
                <p className="mt-1 text-xs text-slate-500">Not set yet? Create it in <Link to="/app/profile" className="font-bold underline">Profile → Security</Link>.</p>
              </div>
              <p className="rounded-lg bg-slate-50 p-3 text-xs text-slate-600">{t("Payment is transferred manually by Radhika Traders to the UPI ID / bank account above, usually within 24–48 hours. You will see the status here.")}</p>
              <button type="submit" data-testid="withdraw-submit" disabled={loading} className="rt-gradient-btn flex w-full items-center justify-center gap-2 rounded-full py-2.5 text-sm font-bold disabled:opacity-60">
                {loading && <Loader2 className="h-4 w-4 animate-spin" />} {t("Submit Request")}
              </button>
            </form>
          )}
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-6">
          <h2 className="mb-4 font-display text-lg font-bold text-slate-900">{t("Your Requests")}</h2>
          {list.length === 0 ? (
            <p className="text-sm text-slate-500" data-testid="withdraw-none">{t("No withdrawal requests yet.")}</p>
          ) : (
            <div className="space-y-3">
              {list.map((w) => (
                <div key={w.id} className={`flex items-center justify-between rounded-xl border p-3 ${highlight === w.id ? "border-amber-400 bg-amber-50 ring-2 ring-amber-300" : "border-slate-100"}`} data-testid={`withdraw-${w.id}`}>
                  <div>
                    <div className="font-mono font-bold text-slate-900">₹{w.amount}</div>
                    <div className="text-xs text-slate-400">{w.method} · {w.details} · {(w.created_at || "").slice(0, 10)}</div>
                    {w.admin_note && <div className="text-xs text-slate-500">{t("Note:")} {w.admin_note}</div>}
                    {w.status === "paid" && (w.proof_url || w.utr || w.proof_expired_at) && (
                      <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-emerald-700" data-testid={`withdraw-proof-${w.id}`}>
                        <Receipt className="h-3.5 w-3.5" /> {w.utr && <span>UTR: <b>{w.utr}</b></span>}
                        {w.proof_url && <a href={fileUrl(w.proof_url)} target="_blank" rel="noreferrer" className="font-semibold underline">{t("View payment proof")}</a>}{!w.proof_url && w.proof_expired_at && <span className="text-slate-400">{t("Payment screenshot expired (kept 60 days)")}</span>}
                      </div>
                    )}
                  </div>
                  <span className={`rounded-full border px-2.5 py-0.5 text-xs font-bold capitalize ${STATUS[w.status]}`}>{t(w.status)}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </DashboardLayout>
  );
}

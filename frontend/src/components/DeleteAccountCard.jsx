import { useEffect, useState } from "react";
import api, { formatApiErrorDetail } from "../lib/api";
import { toast } from "sonner";
import { Trash2, Loader2, Clock } from "lucide-react";
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle } from "./ui/alert-dialog";

export function DeleteAccountCard() {
  const [req, setReq] = useState(undefined);
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => { api.get("/account/delete-request").then(({ data }) => setReq(data)).catch(() => setReq(null)); }, []);

  const submit = async () => {
    setBusy(true);
    try { const { data } = await api.post("/account/delete-request", { reason }); setReq(data); setOpen(false); toast.success("Deletion request sent. We'll process it within 7 working days."); }
    catch (err) { toast.error(formatApiErrorDetail(err.response?.data?.detail)); }
    finally { setBusy(false); }
  };
  const cancel = async () => {
    setBusy(true);
    try { await api.delete("/account/delete-request"); setReq(null); toast.success("Deletion request cancelled — your account stays active."); }
    catch (err) { toast.error(formatApiErrorDetail(err.response?.data?.detail)); }
    finally { setBusy(false); }
  };

  return (
    <div className="rounded-2xl border border-rose-200 bg-rose-50/50 p-5" data-testid="delete-account-card">
      <div className="flex items-start gap-3">
        <div className="rounded-xl bg-rose-100 p-2.5 text-rose-700"><Trash2 className="h-5 w-5" /></div>
        <div className="flex-1">
          <div className="font-display font-bold text-slate-900">Delete my account</div>
          <p className="mt-1 text-xs text-slate-600">Permanently closes your partner account and removes your profile, KYC and bank details. Pending payouts are settled first. Processed within 7 working days.</p>
          {req ? (
            <div className="mt-3 flex flex-wrap items-center gap-3 rounded-xl bg-white p-3 text-sm" data-testid="delete-request-pending">
              <span className="inline-flex items-center gap-1.5 font-semibold text-amber-700"><Clock className="h-4 w-4" /> Request pending since {new Date(req.created_at).toLocaleDateString("en-IN", { day: "2-digit", month: "short" })}</span>
              <button onClick={cancel} disabled={busy} data-testid="delete-request-cancel" className="rounded-full border border-slate-300 px-4 py-1.5 text-xs font-bold text-slate-700 hover:bg-slate-50 disabled:opacity-60">{busy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : "Cancel request"}</button>
            </div>
          ) : req === null ? (
            <button onClick={() => setOpen(true)} data-testid="delete-request-open" className="mt-3 rounded-full bg-rose-600 px-5 py-2 text-xs font-bold text-white hover:bg-rose-700">Request deletion</button>
          ) : null}
        </div>
      </div>
      <AlertDialog open={open} onOpenChange={setOpen}>
        <AlertDialogContent data-testid="delete-request-dialog">
          <AlertDialogHeader>
            <AlertDialogTitle>Delete your account?</AlertDialogTitle>
            <AlertDialogDescription>This will close your Radhika Traders partner account. Your referral code and earnings dashboard will no longer work. You can cancel the request from this page until it is processed.</AlertDialogDescription>
          </AlertDialogHeader>
          <textarea value={reason} onChange={(e) => setReason(e.target.value)} maxLength={500} rows={3} placeholder="Reason (optional) — helps us improve" data-testid="delete-request-reason" className="w-full rounded-xl border border-slate-300 p-3 text-sm focus:outline-none focus:ring-2 focus:ring-rose-300" />
          <AlertDialogFooter>
            <AlertDialogCancel data-testid="delete-request-dismiss">Keep my account</AlertDialogCancel>
            <AlertDialogAction onClick={(e) => { e.preventDefault(); submit(); }} disabled={busy} data-testid="delete-request-confirm" className="bg-rose-600 hover:bg-rose-700">{busy ? <Loader2 className="h-4 w-4 animate-spin" /> : "Yes, request deletion"}</AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}

import { toast } from "sonner";
import { fileUrl } from "../lib/api";
import { maskDigits, maskIfsc, maskName, maskPan, maskUpi } from "../lib/mask";
import { Copy, Smartphone, Landmark, Phone, QrCode, ShieldCheck } from "lucide-react";

function Row({ label, value, shown, testId }) {
  if (!value) return null;
  const copy = () => { navigator.clipboard.writeText(value); toast.success(`${label} copied`); };
  return (
    <div className="flex items-center justify-between gap-3 py-1">
      <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">{label}</span>
      <span className="flex items-center gap-1.5">
        <span className="font-mono text-sm font-bold text-slate-900" data-testid={testId}>{shown ?? value}</span>
        <button type="button" onClick={copy} className="rounded-md bg-slate-100 p-1 text-slate-600 hover:bg-slate-900 hover:text-white" aria-label={`Copy ${label}`}>
          <Copy className="h-3 w-3" />
        </button>
      </span>
    </div>
  );
}

export function PayoutDetails({ w, privacy = false }) {
  const p = w.payout_info || {};
  const isUpi = w.method === "UPI";
  const upi = isUpi ? (w.details || p.upi) : p.upi;
  const acc = isUpi ? p.bank_account : (w.details || p.bank_account);
  const m = (v, fn) => (privacy ? fn(v) : v);
  return (
    <div className="mt-3 rounded-xl border border-amber-200 bg-amber-50/60 p-3" data-testid={`wd-payout-${w.id}`}>
      <div className="mb-1 flex items-center gap-1.5 text-xs font-bold text-amber-800">
        {isUpi ? <Smartphone className="h-3.5 w-3.5" /> : <Landmark className="h-3.5 w-3.5" />} Pay to · {w.method}
      </div>
      {isUpi && <Row label="UPI ID" value={upi} shown={m(upi, maskUpi)} testId={`wd-upi-${w.id}`} />}
      <Row label="Holder" value={p.account_holder} shown={m(p.account_holder, maskName)} />
      <Row label={isUpi ? "Bank A/C" : "A/C No"} value={acc} shown={m(acc, maskDigits)} testId={`wd-acc-${w.id}`} />
      <Row label="IFSC" value={p.ifsc} shown={m(p.ifsc, maskIfsc)} testId={`wd-ifsc-${w.id}`} />
      {p.bank_name && (
        <div className="mt-1 flex items-start gap-1.5 rounded-lg border border-emerald-200 bg-emerald-50 px-2.5 py-1.5 text-xs text-emerald-900" data-testid={`wd-bank-${w.id}`}>
          <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600" />
          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-1.5"><b data-testid={`wd-bank-name-${w.id}`}>{p.bank_name}</b><button type="button" onClick={() => { navigator.clipboard.writeText(p.bank_name); toast.success("Bank name copied"); }} className="rounded-md bg-white/70 p-1 text-emerald-700 hover:bg-emerald-600 hover:text-white" aria-label="Copy bank name" data-testid={`wd-copy-bank-${w.id}`}><Copy className="h-3 w-3" /></button></div>
            {p.branch && !privacy && <div className="flex items-center gap-1.5"><span data-testid={`wd-branch-${w.id}`}>{p.branch}</span><button type="button" onClick={() => { navigator.clipboard.writeText(p.branch); toast.success("Branch copied"); }} className="rounded-md bg-white/70 p-1 text-emerald-700 hover:bg-emerald-600 hover:text-white" aria-label="Copy branch" data-testid={`wd-copy-branch-${w.id}`}><Copy className="h-3 w-3" /></button></div>}
            <div className="text-[10px] font-semibold uppercase tracking-wider text-emerald-700">Verified from IFSC</div>
          </div>
        </div>
      )}
      {!isUpi && p.upi && <Row label="Alt UPI" value={p.upi} shown={m(p.upi, maskUpi)} />}
      {p.upi_qr_url && !privacy && (
        <a href={fileUrl(p.upi_qr_url)} target="_blank" rel="noreferrer" data-testid={`wd-qr-${w.id}`} className="mt-2 flex items-center gap-3 rounded-lg bg-white p-2 ring-1 ring-slate-200 hover:ring-red-300">
          <img src={fileUrl(p.upi_qr_url)} alt="UPI QR" className="h-20 w-20 rounded object-contain" />
          <span className="text-xs font-semibold text-slate-700 flex items-center gap-1"><QrCode className="h-3.5 w-3.5" /> Scan & pay via UPI QR<br /><span className="font-normal text-slate-400">Tap to enlarge</span></span>
        </a>
      )}
      {w.user_mobile && (
        <div className="mt-1 flex items-center gap-1.5 text-xs text-slate-500">
          <Phone className="h-3 w-3" /> {privacy ? <span className="font-semibold">{maskDigits(w.user_mobile, 2)}</span> : <a href={`tel:+91${w.user_mobile}`} className="font-semibold hover:text-red-600">{w.user_mobile}</a>}
          {p.pan && <span className="ml-auto font-mono text-[11px]">PAN {m(p.pan, maskPan)}</span>}
        </div>
      )}
    </div>
  );
}

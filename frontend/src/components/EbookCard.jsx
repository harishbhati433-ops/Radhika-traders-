import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { BookOpen, Download, Loader2, Sparkles } from "lucide-react";
import api from "../lib/api";
import { toast } from "sonner";

// Free Hindi e-book card for the customer panel (Reports & Files + Dashboard)
export function EbookCard({ compact = false }) {
  const [e, setE] = useState(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => { api.get("/ebook/public").then(({ data }) => setE(data)).catch(() => {}); }, []);
  if (!e?.visible) return null;
  const download = async () => {
    setBusy(true);
    try {
      const res = await api.get("/ebook/pdf", { responseType: "blob" });
      const a = document.createElement("a"); a.href = URL.createObjectURL(res.data); a.download = "Bachat-aur-Nivesh-Guide-Radhika-Traders.pdf"; a.click(); URL.revokeObjectURL(a.href);
      toast.success("E-book download शुरू हो गया 📘");
    } catch { toast.error("Download failed — please try again"); }
    finally { setBusy(false); }
  };
  return (
    <section className={`relative overflow-hidden rounded-3xl bg-[#0B0F17] text-white shadow-xl ${compact ? "p-5" : "p-6 sm:p-8"}`} data-testid="ebook-card">
      <div className="pointer-events-none absolute -right-16 -top-16 h-56 w-56 rounded-full bg-red-600/30 blur-3xl" />
      <div className="pointer-events-none absolute -bottom-20 left-10 h-48 w-48 rounded-full bg-amber-500/20 blur-3xl" />
      <div className="relative flex flex-col gap-5 sm:flex-row sm:items-center">
        <div className="flex h-28 w-20 shrink-0 flex-col justify-between rounded-lg border border-amber-400/40 bg-gradient-to-br from-slate-900 to-slate-800 p-2 shadow-2xl ring-1 ring-white/10">
          <span className="text-[6px] font-bold tracking-widest text-amber-300">RADHIKA TRADERS</span>
          <span className="font-display text-[11px] font-extrabold leading-tight">{e.title}</span>
          <span className="rounded bg-red-600 px-1 py-0.5 text-center text-[6px] font-extrabold">FREE</span>
        </div>
        <div className="min-w-0 flex-1">
          <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-400/40 bg-amber-400/10 px-2.5 py-0.5 text-[10px] font-bold text-amber-300"><Sparkles className="h-3 w-3" /> ₹{e.worth} की E-book · आपके लिए FREE</span>
          <h2 className="mt-2 font-display text-xl font-extrabold sm:text-2xl" data-testid="ebook-title">{e.title}</h2>
          {!compact && <p className="mt-1 text-sm text-slate-300">{e.subtitle}</p>}
          <p className="mt-1.5 text-xs text-slate-400"><BookOpen className="mr-1 inline h-3.5 w-3.5" />{e.chapters.length} अध्याय · PDF + Online Reader · बचत, SIP, Insurance, Tax, Fraud से बचाव</p>
        </div>
        <div className="flex shrink-0 flex-col gap-2 sm:items-end">
          <Link to="/app/ebook" data-testid="ebook-read" className="inline-flex items-center justify-center gap-2 rounded-full bg-amber-400 px-5 py-3 text-sm font-extrabold text-slate-950 transition-transform hover:scale-[1.03]"><BookOpen className="h-4 w-4" /> Read Online</Link>
          <button type="button" onClick={download} disabled={busy} data-testid="ebook-download" className="inline-flex items-center justify-center gap-2 rounded-full border border-white/20 px-5 py-2.5 text-xs font-bold text-white hover:bg-white/10 disabled:opacity-60">
            {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Download className="h-4 w-4" />} Download PDF
          </button>
        </div>
      </div>
    </section>
  );
}

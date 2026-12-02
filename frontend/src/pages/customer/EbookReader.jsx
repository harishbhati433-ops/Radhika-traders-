import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { DashboardLayout } from "../../components/DashboardLayout";
import { customerNav } from "./nav";
import api from "../../lib/api";
import { toast } from "sonner";
import { BookOpen, ChevronLeft, ChevronRight, Download, Loader2, List, Quote } from "lucide-react";

const KEY = "rt_ebook_progress";

function Body({ text }) {
  const blocks = useMemo(() => {
    const out = []; let items = [];
    const flush = () => { if (items.length) { out.push({ t: "ul", items }); items = []; } };
    text.replace(/\r/g, "").split("\n").forEach((raw) => {
      const l = raw.trim();
      if (!l) return flush();
      if (l.startsWith("- ") || l.startsWith("• ")) return items.push(l.slice(2));
      if (/^\d[.)]/.test(l)) return items.push(l);
      flush();
      out.push({ t: /^(टिप|सलाह|चेतावनी):/.test(l) ? "tip" : "p", text: l });
    });
    flush(); return out;
  }, [text]);
  return blocks.map((b, i) => b.t === "ul" ? <ul key={i} className="my-3 space-y-1.5 pl-5 marker:text-red-500">{b.items.map((it, j) => <li key={j} className="list-disc">{it}</li>)}</ul>
    : b.t === "tip" ? <p key={i} className="my-4 rounded-r-xl border-l-4 border-amber-500 bg-amber-50 px-4 py-3 font-semibold text-amber-900">{b.text}</p>
    : <p key={i} className="my-3">{b.text}</p>);
}

export default function EbookReader() {
  const [e, setE] = useState(null);
  const [i, setI] = useState(() => Number(localStorage.getItem(KEY) || -1));
  const [busy, setBusy] = useState(false);
  const [toc, setToc] = useState(false);
  useEffect(() => { api.get("/ebook/content").then(({ data }) => setE(data)).catch(() => setE({ missing: true })); }, []);
  useEffect(() => { localStorage.setItem(KEY, String(i)); window.scrollTo({ top: 0, behavior: "smooth" }); }, [i]);

  const download = async () => {
    setBusy(true);
    try {
      const res = await api.get("/ebook/pdf", { responseType: "blob" });
      const a = document.createElement("a"); a.href = URL.createObjectURL(res.data); a.download = "Bachat-aur-Nivesh-Guide-Radhika-Traders.pdf"; a.click(); URL.revokeObjectURL(a.href);
      toast.success("PDF download शुरू हो गया 📘");
    } catch { toast.error("Download failed — please try again"); }
    finally { setBusy(false); }
  };

  if (!e) return <DashboardLayout nav={customerNav} title="Free E-book"><Loader2 className="h-5 w-5 animate-spin text-slate-400" /></DashboardLayout>;
  if (e.missing) return <DashboardLayout nav={customerNav} title="Free E-book"><div className="rounded-2xl border border-dashed p-10 text-center text-sm text-slate-500" data-testid="ebook-unavailable">E-book is not available right now. <Link to="/app/dashboard" className="font-bold text-red-600">Back to dashboard</Link></div></DashboardLayout>;
  const n = e.chapters.length, cur = i >= 0 ? e.chapters[i] : null, pct = Math.round(((i + 1) / n) * 100);

  return (
    <DashboardLayout nav={customerNav} title="Free E-book">
      <div className="grid gap-5 lg:grid-cols-[260px_1fr]" data-testid="ebook-reader">
        <aside className={`${toc ? "block" : "hidden"} lg:block`}>
          <div className="sticky top-4 rounded-2xl border border-slate-200 bg-white p-3">
            <button type="button" onClick={() => { setI(-1); setToc(false); }} data-testid="ebook-toc-intro" className={`flex w-full items-center gap-2 rounded-xl px-3 py-2 text-left text-sm font-bold ${i < 0 ? "bg-red-600 text-white" : "text-slate-800 hover:bg-slate-50"}`}><Quote className="h-4 w-4" /> संस्थापक का संदेश</button>
            <div className="mt-2 px-3 text-[10px] font-bold uppercase tracking-wider text-slate-400">अध्याय</div>
            <ol className="mt-1 max-h-[60vh] space-y-0.5 overflow-y-auto">
              {e.chapters.map((c, j) => (
                <li key={j}><button type="button" onClick={() => { setI(j); setToc(false); }} data-testid={`ebook-toc-${j}`} className={`flex w-full items-start gap-2 rounded-xl px-3 py-2 text-left text-[13px] ${i === j ? "bg-red-600 font-bold text-white" : "text-slate-700 hover:bg-slate-50"}`}><span className={`font-mono text-[11px] ${i === j ? "text-amber-300" : "text-slate-400"}`}>{String(j + 1).padStart(2, "0")}</span><span className="flex-1 leading-snug">{c.title}</span></button></li>
              ))}
            </ol>
          </div>
        </aside>

        <div>
          <div className="relative overflow-hidden rounded-3xl bg-[#0B0F17] p-5 text-white sm:p-6" data-testid="ebook-reader-header">
            <div className="pointer-events-none absolute -right-16 -top-16 h-48 w-48 rounded-full bg-red-600/30 blur-3xl" />
            <div className="relative flex flex-wrap items-center justify-between gap-3">
              <div className="min-w-0">
                <div className="inline-flex items-center gap-1.5 rounded-full border border-amber-400/40 bg-amber-400/10 px-2.5 py-0.5 text-[10px] font-bold text-amber-300"><BookOpen className="h-3 w-3" /> ₹{e.worth} की E-book · आपके लिए FREE</div>
                <h1 className="mt-2 font-display text-xl font-extrabold sm:text-2xl">{e.title}</h1>
                <p className="mt-0.5 text-xs text-slate-300">{e.subtitle}</p>
              </div>
              <div className="flex gap-2">
                <button type="button" onClick={() => setToc(!toc)} data-testid="ebook-toc-toggle" className="inline-flex items-center gap-1.5 rounded-full border border-white/20 px-3.5 py-2 text-xs font-bold lg:hidden"><List className="h-4 w-4" /> अध्याय</button>
                <button type="button" onClick={download} disabled={busy} data-testid="ebook-reader-download" className="inline-flex items-center gap-1.5 rounded-full bg-amber-400 px-4 py-2 text-xs font-extrabold text-slate-950 disabled:opacity-60">{busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Download className="h-4 w-4" />} Download PDF</button>
              </div>
            </div>
            <div className="relative mt-4 h-1.5 overflow-hidden rounded-full bg-white/10"><div className="h-full bg-amber-400 transition-[width] duration-500" style={{ width: `${Math.max(pct, 3)}%` }} /></div>
            <div className="relative mt-1 text-[10px] text-slate-400" data-testid="ebook-progress">{i < 0 ? "शुरुआत" : `अध्याय ${i + 1} / ${n} · ${pct}% पढ़ा`}</div>
          </div>

          <article className="mt-4 rounded-3xl border border-slate-200 bg-white px-5 py-6 text-[15px] leading-[1.75] text-slate-800 sm:px-10 sm:py-8" data-testid="ebook-chapter">
            {cur ? (
              <>
                <div className="text-[11px] font-bold uppercase tracking-[0.2em] text-red-600">अध्याय {String(i + 1).padStart(2, "0")}</div>
                <h2 className="mt-1 border-b-2 border-amber-400 pb-3 font-display text-2xl font-extrabold text-slate-950 sm:text-3xl" data-testid="ebook-chapter-title">{cur.title}</h2>
                <div className="mt-4"><Body text={cur.body} /></div>
              </>
            ) : (
              <>
                <div className="text-[11px] font-bold uppercase tracking-[0.2em] text-red-600">संस्थापक का संदेश</div>
                <h2 className="mt-1 border-b-2 border-amber-400 pb-3 font-display text-2xl font-extrabold text-slate-950 sm:text-3xl">आपके लिए दो शब्द</h2>
                <div className="mt-4 rounded-r-xl border-l-4 border-red-600 bg-red-50/60 px-5 py-4"><Body text={e.founder_message} /></div>
                <p className="mt-4 font-display text-lg font-extrabold text-red-800">— हरीश भाटी</p><p className="text-xs text-slate-500">Founder, Radhika Traders</p>
              </>
            )}
          </article>

          <div className="mt-4 flex items-center justify-between gap-3">
            <button type="button" onClick={() => setI(Math.max(-1, i - 1))} disabled={i < 0} data-testid="ebook-prev" className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-white px-4 py-2.5 text-sm font-bold text-slate-700 disabled:opacity-40"><ChevronLeft className="h-4 w-4" /> पिछला</button>
            {i < n - 1 ? (
              <button type="button" onClick={() => setI(i + 1)} data-testid="ebook-next" className="rt-gradient-btn inline-flex items-center gap-1.5 rounded-full px-5 py-2.5 text-sm font-bold">{i < 0 ? "पढ़ना शुरू करें" : "अगला अध्याय"} <ChevronRight className="h-4 w-4" /></button>
            ) : (
              <Link to="/app/my-campaigns" data-testid="ebook-finish" className="rt-gradient-btn inline-flex items-center gap-1.5 rounded-full px-5 py-2.5 text-sm font-bold">🎉 पूरा हुआ — कमाई शुरू करें <ChevronRight className="h-4 w-4" /></Link>
            )}
          </div>
        </div>
      </div>
    </DashboardLayout>
  );
}

import { useEffect, useState } from "react";
import { DashboardLayout } from "../../components/DashboardLayout";
import { adminNav } from "./nav";
import api, { formatApiErrorDetail } from "../../lib/api";
import { getToken } from "../../lib/portal";
import { Input } from "../../components/ui/input";
import { Label } from "../../components/ui/label";
import { Textarea } from "../../components/ui/textarea";
import { Switch } from "../../components/ui/switch";
import { toast } from "sonner";
import { Loader2, Save, Eye, EyeOff, Plus, Trash2, ArrowUp, ArrowDown, FileText, RotateCcw, BookOpen, Download, Users } from "lucide-react";

const TITLE = "Website: Free E-book";

export default function AdminEbook() {
  const [e, setE] = useState(null);
  const [busy, setBusy] = useState("");
  useEffect(() => { api.get("/admin/ebook").then(({ data }) => setE(data)).catch(() => toast.error("Could not load e-book")); }, []);

  const set = (k) => (ev) => setE({ ...e, [k]: ev.target.value });
  const ch = e?.chapters || [];
  const setCh = (c) => setE({ ...e, chapters: c });
  const edit = (i, k, v) => setCh(ch.map((c, j) => (j === i ? { ...c, [k]: v } : c)));
  const move = (i, d) => { const c = [...ch]; const j = i + d; if (j < 0 || j >= c.length) return; [c[i], c[j]] = [c[j], c[i]]; setCh(c); };

  const save = async (next = e, msg = "E-book saved — PDF rebuilt") => {
    setBusy("save");
    try {
      const { data } = await api.put("/admin/ebook", { visible: next.visible, worth: Number(next.worth) || 0, title: next.title, subtitle: next.subtitle, founder_message: next.founder_message, chapters: next.chapters.map(({ title, body }) => ({ title, body })) });
      setE(data); toast.success(msg);
    } catch (err) { toast.error(formatApiErrorDetail(err.response?.data?.detail)); }
    finally { setBusy(""); }
  };
  const toggle = (v) => { const next = { ...e, visible: v }; setE(next); save(next, v ? "E-book is now visible to customers" : "E-book hidden from customers"); };
  const reset = async () => {
    if (!window.confirm("Restore the original e-book content? Your edits will be replaced.")) return;
    setBusy("reset");
    try { const { data } = await api.post("/admin/ebook/reset"); setE(data); toast.success("Default content restored"); }
    catch (err) { toast.error(formatApiErrorDetail(err.response?.data?.detail)); }
    finally { setBusy(""); }
  };
  const preview = async () => {
    setBusy("pdf");
    try {
      const res = await fetch(`${process.env.REACT_APP_BACKEND_URL}/api/admin/ebook/pdf`, { headers: { Authorization: `Bearer ${getToken()}` } });
      if (!res.ok) throw new Error("Preview failed");
      window.open(URL.createObjectURL(await res.blob()), "_blank", "noopener");
    } catch (err) { toast.error(err.message); }
    finally { setBusy(""); }
  };

  if (!e) return <DashboardLayout nav={adminNav} title={TITLE}><Loader2 className="h-5 w-5 animate-spin text-slate-400" /></DashboardLayout>;
  const s = e.stats || { readers: 0, downloads: 0, recent: [] };
  return (
    <DashboardLayout nav={adminNav} title={TITLE}>
      <div className="mb-5 grid gap-3 sm:grid-cols-3">
        <div className="rounded-2xl border border-slate-200 bg-white p-4" data-testid="ebook-stat-readers"><div className="flex items-center gap-2 text-xs font-semibold text-slate-500"><Users className="h-4 w-4" /> Customers who downloaded</div><div className="mt-1 font-mono text-2xl font-bold text-slate-900">{s.readers}</div></div>
        <div className="rounded-2xl border border-slate-200 bg-white p-4" data-testid="ebook-stat-downloads"><div className="flex items-center gap-2 text-xs font-semibold text-slate-500"><Download className="h-4 w-4" /> Total downloads</div><div className="mt-1 font-mono text-2xl font-bold text-slate-900">{s.downloads}</div></div>
        <div className={`flex items-center justify-between rounded-2xl border p-4 ${e.visible ? "border-emerald-200 bg-emerald-50" : "border-slate-200 bg-slate-50"}`} data-testid="ebook-visible-card">
          <div><div className="text-xs font-semibold text-slate-500">Customer panel</div><div className={`font-bold ${e.visible ? "text-emerald-700" : "text-slate-600"}`} data-testid="ebook-visible-status">{e.visible ? "Visible" : "Hidden"}</div></div>
          <label className="flex items-center gap-2 text-xs font-semibold text-slate-600">{e.visible ? <Eye className="h-4 w-4 text-emerald-600" /> : <EyeOff className="h-4 w-4" />}<Switch checked={e.visible} onCheckedChange={toggle} data-testid="ebook-visible-switch" /></label>
        </div>
      </div>

      <div className="rounded-2xl border border-slate-200 bg-white p-5" data-testid="ebook-editor">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2"><BookOpen className="h-5 w-5 text-red-600" /><h2 className="font-display text-lg font-bold text-slate-900">E-book content</h2></div>
          <div className="flex flex-wrap gap-2">
            <button type="button" onClick={preview} disabled={!!busy} data-testid="ebook-preview" className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-white px-4 py-2 text-xs font-bold text-slate-700 hover:bg-slate-50 disabled:opacity-60">{busy === "pdf" ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <FileText className="h-3.5 w-3.5" />} Preview PDF</button>
            <button type="button" onClick={reset} disabled={!!busy} data-testid="ebook-reset" className="inline-flex items-center gap-1.5 rounded-full border border-rose-200 px-4 py-2 text-xs font-bold text-rose-700 hover:bg-rose-50 disabled:opacity-60"><RotateCcw className="h-3.5 w-3.5" /> Restore default</button>
            <button type="button" onClick={() => save()} disabled={!!busy} data-testid="ebook-save" className="inline-flex items-center gap-1.5 rounded-full bg-red-600 px-5 py-2 text-xs font-bold text-white hover:bg-red-700 disabled:opacity-60">{busy === "save" ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Save className="h-3.5 w-3.5" />} Save & rebuild PDF</button>
          </div>
        </div>
        <p className="mt-1 text-xs text-slate-500">Hindi/English दोनों लिख सकते हैं। Chapter body में खाली लाइन = नया paragraph, "- " से शुरू = bullet, "1." से शुरू = numbered step, "टिप:" / "सलाह:" / "चेतावनी:" से शुरू = highlighted box.</p>

        <div className="mt-4 grid gap-3 md:grid-cols-[1fr_1fr_160px]">
          <div><Label htmlFor="eb-title">Title</Label><Input id="eb-title" value={e.title} onChange={set("title")} maxLength={80} className="mt-1" data-testid="ebook-title-input" /></div>
          <div><Label htmlFor="eb-sub">Subtitle</Label><Input id="eb-sub" value={e.subtitle} onChange={set("subtitle")} maxLength={200} className="mt-1" data-testid="ebook-subtitle-input" /></div>
          <div><Label htmlFor="eb-worth">Worth (₹) shown as "FREE"</Label><Input id="eb-worth" type="number" min={0} value={e.worth ?? 499} onChange={set("worth")} className="mt-1 font-mono font-bold" data-testid="ebook-worth-input" /></div>
        </div>
        <div className="mt-3"><Label htmlFor="eb-msg">Founder's message</Label><Textarea id="eb-msg" value={e.founder_message} onChange={set("founder_message")} maxLength={2500} rows={4} className="mt-1" data-testid="ebook-message-input" /></div>

        <div className="mt-6 flex items-center justify-between">
          <h3 className="font-display text-base font-bold text-slate-900">Chapters <span className="rounded-full bg-slate-100 px-2 text-xs text-slate-500">{ch.length}</span></h3>
          <button type="button" onClick={() => setCh([...ch, { title: "", body: "" }])} data-testid="ebook-add-chapter" className="inline-flex items-center gap-1 rounded-full bg-slate-900 px-3.5 py-1.5 text-xs font-bold text-white"><Plus className="h-3.5 w-3.5" /> Add chapter</button>
        </div>
        <div className="mt-3 space-y-3">
          {ch.map((c, i) => (
            <details key={i} className="rounded-2xl border border-slate-200 bg-slate-50 open:bg-white" data-testid={`ebook-chapter-${i}`}>
              <summary className="flex cursor-pointer items-center gap-3 px-4 py-3">
                <span className="rounded-lg bg-red-600 px-2 py-0.5 font-mono text-[11px] font-bold text-white">{String(i + 1).padStart(2, "0")}</span>
                <span className="flex-1 truncate text-sm font-bold text-slate-900">{c.title || "Untitled chapter"}</span>
                <span className="flex items-center gap-0.5" onClick={(ev) => ev.preventDefault()}>
                  <button type="button" onClick={() => move(i, -1)} disabled={i === 0} className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 disabled:opacity-30" data-testid={`ebook-chapter-${i}-up`}><ArrowUp className="h-4 w-4" /></button>
                  <button type="button" onClick={() => move(i, 1)} disabled={i === ch.length - 1} className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 disabled:opacity-30" data-testid={`ebook-chapter-${i}-down`}><ArrowDown className="h-4 w-4" /></button>
                  <button type="button" onClick={() => ch.length > 1 && setCh(ch.filter((_, j) => j !== i))} disabled={ch.length <= 1} className="rounded-lg p-1.5 text-rose-600 hover:bg-rose-50 disabled:opacity-30" data-testid={`ebook-chapter-${i}-delete`}><Trash2 className="h-4 w-4" /></button>
                </span>
              </summary>
              <div className="space-y-3 px-4 pb-4">
                <Input value={c.title} onChange={(ev) => edit(i, "title", ev.target.value)} maxLength={120} placeholder="Chapter title" data-testid={`ebook-chapter-${i}-title`} />
                <Textarea value={c.body} onChange={(ev) => edit(i, "body", ev.target.value)} maxLength={6000} rows={10} placeholder="Chapter text…" className="font-[inherit] text-sm leading-relaxed" data-testid={`ebook-chapter-${i}-body`} />
              </div>
            </details>
          ))}
        </div>
      </div>

      {!!s.recent.length && (
        <div className="mt-6 overflow-hidden rounded-2xl border border-slate-200 bg-white" data-testid="ebook-recent">
          <div className="border-b border-slate-100 px-4 py-3 text-sm font-bold text-slate-800">Recent downloads</div>
          <table className="w-full text-sm"><tbody className="divide-y divide-slate-100">
            {s.recent.map((r) => <tr key={r.user_id}><td className="px-4 py-2.5 font-semibold text-slate-900">{r.name || "—"}</td><td className="hidden px-4 py-2.5 text-slate-500 sm:table-cell">{r.email}</td><td className="px-4 py-2.5 text-xs text-slate-500">{r.count}×</td><td className="px-4 py-2.5 text-right text-xs text-slate-500">{new Date(r.last_at).toLocaleString("en-IN", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" })}</td></tr>)}
          </tbody></table>
        </div>
      )}
    </DashboardLayout>
  );
}

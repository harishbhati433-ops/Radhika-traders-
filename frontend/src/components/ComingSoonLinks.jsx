import { Link, useLocation } from "react-router-dom";
import { ChevronRight } from "lucide-react";
import { COMING_SOON, useComingSoonFlags } from "../lib/comingSoon";
import { useT } from "../lib/i18n";

const TONES = {
  red: { card: "border-red-200 bg-red-50 hover:bg-red-100", active: "ring-2 ring-red-500", icon: "bg-white text-red-600", title: "text-red-700" },
  amber: { card: "border-amber-200 bg-amber-50 hover:bg-amber-100", active: "ring-2 ring-amber-500", icon: "bg-white text-amber-600", title: "text-amber-800" },
};

export function ComingSoonLinks({ onNavigate }) {
  const flags = useComingSoonFlags();
  const loc = useLocation();
  const t = useT();
  const items = COMING_SOON.filter((c) => !flags || flags[c.key]);
  if (!items.length) return null;
  return (
    <div className="mt-2 flex flex-col gap-2 border-t border-slate-100 pt-2" data-testid="coming-soon-links">
      {items.map((c) => {
        const tone = TONES[c.tone];
        const Icon = c.icon;
        const active = loc.pathname === c.to;
        return (
          <Link key={c.key} to={c.to} onClick={onNavigate} data-testid={`side-coming-${c.kind}`}
            className={`relative flex items-center gap-2.5 rounded-xl border px-2.5 py-2.5 transition-colors ${tone.card} ${active ? tone.active : ""}`}>
            <span className="absolute -top-2 right-2 rounded-full bg-orange-500 px-2 py-0.5 text-[9px] font-extrabold uppercase tracking-wide text-white shadow">{t("Coming Soon")}</span>
            <span className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-lg shadow-sm ${tone.icon}`}><Icon style={{ width: 20, height: 20 }} /></span>
            <span className="min-w-0 flex-1">
              <span className={`block truncate text-[13px] font-extrabold ${tone.title}`}>{t(c.label)}</span>
              <span className="block truncate text-[10.5px] font-medium text-slate-600">{t(c.sub)}</span>
            </span>
            <ChevronRight style={{ width: 16, height: 16 }} className="shrink-0 text-slate-500" />
          </Link>
        );
      })}
    </div>
  );
}

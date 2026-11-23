import { useEffect, useState } from "react";
import { CreditCard, ChevronDown, ExternalLink, Zap, Building2 } from "lucide-react";
import api from "../lib/api";
import { useT } from "../lib/i18n";

// Sidebar accordion: "Free PAN Card" -> Instant e-PAN + NSDL PAN (same tracked links as PanApplyCard)
export function PanSidebarMenu() {
  const [links, setLinks] = useState([]);
  const [open, setOpen] = useState(false);
  const t = useT();
  useEffect(() => { api.get("/pan/links").then(({ data }) => setLinks(data)).catch(() => {}); }, []);
  if (!links.length) return null;
  const go = (l) => { api.post("/pan/click", { provider: l.key }).catch(() => {}); window.open(l.url, "_blank", "noopener"); };
  return (
    <div className="rounded-lg" data-testid="side-pan-menu">
      <button type="button" onClick={() => setOpen(!open)} aria-expanded={open} data-testid="side-group-pan-card"
        className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-[13px] font-bold text-slate-800 transition-colors hover:bg-slate-100">
        <CreditCard style={{ width: 16, height: 16 }} className="shrink-0 text-slate-500" />
        <span className="flex-1 truncate">{t("Free PAN Card")}</span>
        <span className="rounded-full bg-slate-100 px-1.5 text-[10px] font-bold text-slate-500">{links.length}</span>
        <ChevronDown style={{ width: 14, height: 14 }} className={`shrink-0 text-slate-400 transition-transform ${open ? "rotate-180" : ""}`} />
      </button>
      <div className={`grid transition-[grid-template-rows] duration-200 ${open ? "grid-rows-[1fr]" : "grid-rows-[0fr]"}`}>
        <div className="overflow-hidden"><div className="flex flex-col gap-0.5 py-0.5">
          {links.map((l) => {
            const epan = l.key === "epan";
            const Icon = epan ? Zap : Building2;
            return (
              <button key={l.key} type="button" onClick={() => go(l)} data-testid={`side-pan-link-${l.key}`}
                className="flex items-center gap-2.5 rounded-lg py-2 pl-9 pr-3 text-left text-[13px] font-semibold text-slate-600 transition-colors hover:bg-slate-100">
                <Icon style={{ width: 16, height: 16 }} className={`shrink-0 ${epan ? "text-emerald-600" : "text-sky-600"}`} />
                <span className="flex-1 truncate">{l.label}</span>
                <ExternalLink style={{ width: 12, height: 12 }} className="shrink-0 text-slate-400" />
              </button>
            );
          })}
        </div></div>
      </div>
    </div>
  );
}

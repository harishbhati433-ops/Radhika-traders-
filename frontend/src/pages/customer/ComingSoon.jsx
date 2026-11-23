import { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { Lightbulb, Smartphone, SatelliteDish, Droplets, Flame, Zap, ShoppingCart, ShoppingBag, Package, Percent, Megaphone, Sparkles } from "lucide-react";
import { DashboardLayout } from "../../components/DashboardLayout";
import { customerNav } from "./nav";
import { COMING_SOON, useComingSoonFlags } from "../../lib/comingSoon";
import { useT } from "../../lib/i18n";

const Bubble = ({ icon: Icon, className, color }) => (
  <span className={`absolute flex h-14 w-14 items-center justify-center rounded-full bg-white shadow-lg ring-1 ring-slate-100 ${className}`}>
    <Icon className={`h-7 w-7 ${color}`} />
  </span>
);

function BillsArt() {
  return (
    <div className="relative mx-auto h-64 w-64" data-testid="coming-soon-art-bills">
      <Bubble icon={Lightbulb} color="text-amber-500" className="left-1/2 top-0 -translate-x-1/2 animate-bounce [animation-duration:3s]" />
      <Bubble icon={Smartphone} color="text-sky-600" className="left-0 top-10" />
      <Bubble icon={SatelliteDish} color="text-violet-600" className="right-0 top-10" />
      <Bubble icon={Droplets} color="text-sky-500" className="left-2 bottom-6" />
      <Bubble icon={Flame} color="text-red-500" className="right-2 bottom-6" />
      <div className="absolute left-1/2 top-16 h-44 w-24 -translate-x-1/2 rounded-[1.4rem] border-[5px] border-slate-800 bg-slate-900 shadow-2xl">
        <div className="mx-auto mt-1 h-1.5 w-8 rounded-full bg-slate-700" />
        <div className="mx-1.5 mt-2 flex h-32 flex-col items-center justify-center gap-2 rounded-xl bg-gradient-to-b from-red-50 to-white">
          <span className="flex h-12 w-12 items-center justify-center rounded-full bg-red-600 text-white shadow-md"><Zap className="h-6 w-6" /></span>
          <span className="h-1.5 w-12 rounded-full bg-emerald-300" /><span className="h-1.5 w-8 rounded-full bg-emerald-300" />
        </div>
      </div>
    </div>
  );
}

function ShoppingArt() {
  return (
    <div className="relative mx-auto h-64 w-64" data-testid="coming-soon-art-shopping">
      <span className="absolute right-2 top-2 flex h-14 w-14 rotate-12 items-center justify-center rounded-xl bg-red-600 text-white shadow-lg"><Percent className="h-7 w-7" /></span>
      <Bubble icon={ShoppingBag} color="text-amber-600" className="left-2 top-6 animate-bounce [animation-duration:3s]" />
      <Bubble icon={Package} color="text-amber-700" className="left-0 bottom-8" />
      <Bubble icon={ShoppingBag} color="text-red-500" className="right-0 bottom-10" />
      <div className="absolute left-1/2 top-1/2 flex h-36 w-36 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full bg-gradient-to-br from-amber-100 to-red-100 shadow-xl">
        <ShoppingCart className="h-20 w-20 text-slate-800" strokeWidth={1.6} />
      </div>
    </div>
  );
}

const COPY = {
  bills: { hi: "यह सेवा जल्द ही आपके लिए उपलब्ध होगी।", en: "Soon you can pay your Utility Bills & Recharges directly from", Art: BillsArt },
  shopping: { hi: "हमारी Online Shopping सेवा जल्द ही शुरू होने वाली है।", en: "Soon you can explore and shop a wide range of products directly from", Art: ShoppingArt },
};

export default function ComingSoon({ kind }) {
  const item = COMING_SOON.find((c) => c.kind === kind);
  const flags = useComingSoonFlags();
  const navigate = useNavigate();
  const t = useT();
  useEffect(() => { if (flags && !flags[item.key]) navigate("/app/dashboard", { replace: true }); }, [flags, item.key, navigate]);
  const { hi, en, Art } = COPY[kind];
  return (
    <DashboardLayout nav={customerNav} title={item.label}>
      <div className="mx-auto max-w-md rounded-3xl border border-red-100 bg-gradient-to-b from-red-50/70 to-white px-6 py-10 text-center shadow-sm" data-testid={`coming-soon-page-${kind}`}>
        <Art />
        <div className="relative mx-auto mt-8 w-fit">
          <Sparkles className="absolute -left-8 -top-3 h-6 w-6 text-amber-400" />
          <Sparkles className="absolute -right-8 -top-3 h-6 w-6 text-amber-400" />
          <div className="-rotate-3 rounded-2xl bg-red-600 px-8 py-4 text-white shadow-xl ring-4 ring-red-200" data-testid="coming-soon-badge">
            <Megaphone className="absolute -left-4 -top-4 h-9 w-9 rotate-[-15deg] text-amber-400 drop-shadow" />
            <div className="font-display text-4xl font-extrabold leading-none">Coming</div>
            <div className="font-display text-3xl font-extrabold leading-none text-amber-300">Soon</div>
          </div>
        </div>
        <p className="mt-8 text-lg font-extrabold leading-snug text-slate-900">{hi}</p>
        <p className="mt-3 text-base text-slate-600">{en} <b className="text-red-600">Radhika Traders.</b></p>
        <button type="button" onClick={() => navigate("/app/dashboard")} data-testid="coming-soon-back-dashboard" className="mt-8 rounded-full bg-slate-900 px-6 py-2.5 text-sm font-bold text-white hover:bg-slate-800">{t("Back to Dashboard")}</button>
      </div>
    </DashboardLayout>
  );
}

import { useEffect, useState } from "react";
import { Receipt, ShoppingCart } from "lucide-react";
import api from "./api";

export const COMING_SOON = [
  { key: "bill_pay_visible", to: "/app/bill-payments", kind: "bills", label: "Bill Payments & Recharges", sub: "Electricity, Mobile, DTH, Water & Gas Bills", icon: Receipt, tone: "red" },
  { key: "shopping_visible", to: "/app/online-shopping", kind: "shopping", label: "Online Shopping", sub: "Explore Products & Shop Online", icon: ShoppingCart, tone: "amber" },
];

let cache = null;
const EVT = "rt:coming-soon";
export const setComingSoonFlags = (d) => { cache = { bill_pay_visible: d.bill_pay_visible !== false, shopping_visible: d.shopping_visible !== false }; window.dispatchEvent(new Event(EVT)); };

export function useComingSoonFlags() {
  const [flags, setFlags] = useState(cache);
  useEffect(() => {
    const sync = () => setFlags(cache);
    window.addEventListener(EVT, sync);
    if (!cache) api.get("/settings/public").then(({ data }) => setComingSoonFlags(data)).catch(() => {});
    return () => window.removeEventListener(EVT, sync);
  }, []);
  return flags;
}

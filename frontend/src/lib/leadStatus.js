export const INVEST_TYPES = ["SIP", "Lump Sum", "Fund Add"];
export const TRADE_TYPES = ["First Trade", "Trade", "F&O Trade", "Turnover"];

// Must mirror backend lead_timeline.ACCOUNT_STATUSES (order = progression)
export const ACCOUNT_STATUSES = ["pending", "in_progress", "account_opened", "account_exists", "trade_pending", "trade_done", "rejected"];

export const accountLabel = (st, ctype = "") => {
  const act = INVEST_TYPES.includes(ctype) ? "Investment" : "Trade";
  return { pending: "Not Started", in_progress: "In Progress", account_opened: "Account Open", account_exists: "Account Already Open",
    trade_pending: `${act} Pending`, trade_done: `${act} Done`, rejected: "Account Rejected" }[st] || (st || "").replace(/_/g, " ");
};

export const ACCOUNT_TONE = {
  pending: "bg-slate-100 text-slate-600 border-slate-200",
  in_progress: "bg-amber-50 text-amber-700 border-amber-200",
  account_opened: "bg-sky-50 text-sky-700 border-sky-200",
  account_exists: "bg-cyan-50 text-cyan-700 border-cyan-200",
  trade_pending: "bg-orange-50 text-orange-700 border-orange-200",
  trade_done: "bg-indigo-50 text-indigo-700 border-indigo-200",
  rejected: "bg-rose-50 text-rose-700 border-rose-200",
};

// Admin/employee action buttons, type-aware. Final-action statuses only make sense for trade/investment campaigns.
export const accountActions = (ctype = "") => {
  const needsAction = INVEST_TYPES.includes(ctype) || TRADE_TYPES.includes(ctype);
  const base = [
    ["in_progress", "bg-amber-500 text-white"],
    ["account_opened", "bg-sky-500 text-white"],
    ["account_exists", "bg-cyan-600 text-white"],
  ];
  const act = needsAction ? [["trade_pending", "bg-orange-500 text-white"], ["trade_done", "bg-indigo-600 text-white"]] : [];
  return [...base, ...act, ["pending", "border border-slate-200 text-slate-700"], ["rejected", "bg-slate-700 text-white"]];
};

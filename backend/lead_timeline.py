"""Lead journey timeline (customer + admin view) derived from lead.status / account_status / status_history."""
from datetime import datetime, timezone
from typing import Optional

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Response

TRADE_TYPES = {"First Trade", "Trade", "F&O Trade", "Turnover"}
INVEST_TYPES = {"SIP", "Lump Sum", "Fund Add"}
SPECIAL = {"Card Activation": "Card activated", "Loan Disbursal": "Loan disbursed", "Policy Issued": "Policy issued", "App Install": "App installed", "KYC Complete": "KYC completed"}

# account_status values an admin/employee can set. Order = progression.
ACCOUNT_STATUSES = ("pending", "in_progress", "account_opened", "account_exists", "trade_pending", "trade_done", "rejected")
OPENED = ("account_opened", "account_exists", "trade_pending", "trade_done")


def account_label(st: str, ctype: str = "") -> str:
    act = "Investment" if ctype in INVEST_TYPES else "Trade"
    return {"pending": "Not Started", "in_progress": "In Progress", "account_opened": "Account Open", "account_exists": "Account Already Open",
            "trade_pending": f"{act} Pending", "trade_done": f"{act} Done", "rejected": "Account Rejected"}.get(st or "", (st or "").replace("_", " ").title())


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def history_entry(by: str, status: Optional[str] = None, account_status: Optional[str] = None, note: str = "", event: str = "") -> dict:
    return {"at": _now(), "by": by, "status": status, "account_status": account_status, "note": note or "", "event": event}


def _stages(ctype: str, campaign: dict) -> list:
    """Ordered list of (key, title, hint). The final-action step wording depends on the campaign type."""
    hold = campaign.get("payment_timeline") or "Partner usually confirms within 4–7 working days."
    first = ("submitted", "Lead submitted", "Help your customer complete the application. " + hold)
    if ctype in TRADE_TYPES:
        return [first, ("account_opened", "Account opened", "Account is active. Customer's first trade is pending."), ("trade_done", "Trade done", "Trade confirmed by the partner."), ("paid", "Payout credited", "Commission added to your wallet.")]
    if ctype in INVEST_TYPES:
        return [first, ("account_opened", "Account opened", "Account/KYC is complete. First investment (SIP/lump sum) is pending."), ("trade_done", "Investment done", "Investment confirmed by the partner."), ("paid", "Payout credited", "Commission added to your wallet.")]
    if ctype in SPECIAL:
        return [first, ("account_opened", SPECIAL[ctype], "Confirmed by the partner."), ("paid", "Payout credited", "Commission added to your wallet.")]
    return [first, ("account_opened", "Account opened", "Application complete and approved."), ("paid", "Payout credited", "Commission added to your wallet.")]


def _first_at(hist: list, pred) -> Optional[str]:
    for h in hist:
        if pred(h):
            return h.get("at")
    return None


def build_timeline(lead: dict, campaign: dict) -> dict:
    ctype = campaign.get("campaign_type") or "Account Opening"
    stages = _stages(ctype, campaign)
    hist = sorted(lead.get("status_history") or [], key=lambda h: h.get("at") or "")
    status, acct = lead.get("status"), lead.get("account_status")
    needs_action = any(k == "trade_done" for k, _, _ in stages)
    paid_at = _first_at(hist, lambda h: h.get("event") == "paid")
    if not paid_at and lead.get("fund_history"):
        paid_at = lead["fund_history"][-1].get("at")
    reached = {"submitted": lead.get("created_at")}
    prog_at = _first_at(hist, lambda h: h.get("account_status") == "in_progress")
    if acct == "in_progress" or (prog_at and acct in OPENED):
        reached["in_progress"] = prog_at or lead.get("updated_at")
    if acct in OPENED or status == "approved":
        reached["account_opened"] = _first_at(hist, lambda h: h.get("account_status") in OPENED or h.get("status") == "approved") or lead.get("updated_at")
    if acct == "trade_done":
        reached["trade_done"] = _first_at(hist, lambda h: h.get("account_status") == "trade_done") or lead.get("updated_at")
    if status == "approved" and (not needs_action or acct == "trade_done"):
        reached["paid"] = paid_at or _first_at(hist, lambda h: h.get("status") == "approved") or lead.get("updated_at")

    if "in_progress" in reached:
        stages.insert(1, ("in_progress", "Application in progress", "Customer's application/KYC is being processed by the partner."))
    if acct in OPENED and (acct == "account_exists" or _first_at(hist, lambda h: h.get("account_status") == "account_exists")):
        act = "Investment" if ctype in INVEST_TYPES else "Trade"
        stages = [(k, "Account already open", f"Customer already had an account with this partner. {act} is pending.") if k == "account_opened" else (k, t, h) for k, t, h in stages]

    items, done_count = [], 0
    for key, title, hint in stages:
        at = reached.get(key)
        items.append({"key": key, "title": title, "at": at, "hint": hint, "state": "done" if at else "upcoming"})
        done_count += 1 if at else 0

    if status == "duplicate":
        summary = {"state": "duplicate", "title": "Duplicate", "subtitle": "Payout not eligible — this customer already applied in this campaign"}
        items = [items[0], {"key": "duplicate", "title": "Marked duplicate", "at": lead.get("created_at"), "hint": lead.get("duplicate_reason") or f"Original lead {lead.get('duplicate_of', '')}", "state": "danger"}]
    elif status == "rejected" or acct == "rejected":
        rej_at = _first_at(hist, lambda h: h.get("status") == "rejected" or h.get("account_status") == "rejected") or lead.get("updated_at")
        summary = {"state": "rejected", "title": "Rejected", "subtitle": lead.get("reject_reason") or "Application was not approved by the partner"}
        items = [i for i in items if i["state"] == "done"] + [{"key": "rejected", "title": "Application rejected", "at": rej_at, "hint": lead.get("reject_reason") or "Not approved by the partner.", "state": "danger"}]
    elif "paid" in reached:
        summary = {"state": "success", "title": "Success", "subtitle": stages[-2][1] + " · payout credited"}
    else:
        nxt = next((i for i in items if i["state"] == "upcoming"), None)
        if nxt:
            nxt["state"] = "current"
        act = "Trade" if ctype in TRADE_TYPES else "Investment"
        pending_label = {"in_progress": "Application in progress", "account_opened": "Account opening pending", "trade_done": f"{act} pending", "paid": "Payout pending"}.get(nxt["key"] if nxt else "paid", "In progress")
        if acct == "in_progress" and nxt and nxt["key"] == "account_opened":
            pending_label = "Application in progress · account opening pending"
        if acct == "trade_pending":
            pending_label = f"{act} pending"
        summary = {"state": "in_progress", "title": "In progress", "subtitle": pending_label, "account_label": account_label(acct, ctype)}

    # oldest first: the journey reads top → bottom
    payout = campaign.get("payout_amount") or 0
    return {"summary": summary, "steps": items, "campaign_type": ctype, "payout": payout, "paid_total": lead.get("fund_total", 0)}


def build_router(db, get_current_user, require_perm) -> APIRouter:
    r = APIRouter()

    async def _load(lid: str):
        if not ObjectId.is_valid(lid):
            raise HTTPException(status_code=404, detail="Lead not found")
        lead = await db.leads.find_one({"_id": ObjectId(lid)})
        if not lead:
            raise HTTPException(status_code=404, detail="Lead not found")
        camp = await db.campaigns.find_one({"_id": ObjectId(lead["campaign_id"])}, {"campaign_type": 1, "payout_amount": 1, "logo_url": 1, "company": 1, "offer_name": 1, "lead_fields": 1, "payment_timeline": 1, "slug": 1}) if ObjectId.is_valid(lead.get("campaign_id", "")) else None
        return lead, camp or {}

    def _out(lead: dict, camp: dict, include_partner: bool) -> dict:
        labels = {f["key"]: f.get("label", f["key"]) for f in camp.get("lead_fields", [])}
        o = {"id": str(lead["_id"]), "lead_id": lead["lead_id"], "token": lead.get("token", ""), "customer_name": lead.get("customer_name", ""), "mobile": lead.get("mobile", ""), "email": lead.get("email", ""),
             "campaign_name": lead.get("campaign_name", ""), "campaign_slug": camp.get("slug") or lead.get("slug", ""), "company": camp.get("company", ""), "logo_url": camp.get("logo_url", ""),
             "status": lead.get("status"), "account_status": lead.get("account_status"), "reject_reason": lead.get("reject_reason", ""), "duplicate_of": lead.get("duplicate_of"), "created_at": lead.get("created_at"), "updated_at": lead.get("updated_at"),
             "details": [{"key": k, "label": labels.get(k, k.replace("_", " ").title()), "value": v} for k, v in (lead.get("data") or {}).items() if v],
             **build_timeline(lead, camp)}
        if include_partner:
            o["partner"] = {"id": lead.get("partner_id"), "name": lead.get("partner_name", ""), "ref_code": lead.get("ref_code", "")}
        return o

    @r.get("/my-leads/{lid}")
    async def my_lead_detail(lid: str, response: Response, user: dict = Depends(get_current_user)):
        response.headers["Cache-Control"] = "no-store"
        lead, camp = await _load(lid)
        if lead.get("partner_id") != user["id"]:
            raise HTTPException(status_code=404, detail="Lead not found")
        return _out(lead, camp, False)

    @r.get("/admin/leads/{lid}/journey")
    async def admin_lead_journey(lid: str, response: Response, admin: dict = Depends(require_perm("leads", "view"))):
        response.headers["Cache-Control"] = "no-store"
        lead, camp = await _load(lid)
        o = _out(lead, camp, True)
        if lead.get("partner_id") and ObjectId.is_valid(lead["partner_id"]):
            p = await db.users.find_one({"_id": ObjectId(lead["partner_id"])}, {"mobile": 1, "email": 1})
            o["partner"].update({"mobile": (p or {}).get("mobile", ""), "email": (p or {}).get("email", "")})
        return o

    @r.get("/me/celebrations")
    async def my_celebrations(response: Response, user: dict = Depends(get_current_user)):
        response.headers["Cache-Control"] = "no-store"
        from datetime import timedelta
        since = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat()
        rows = await db.transactions.find({"user_id": user["id"], "source": "lead_fund", "type": "credit", "celebrated": {"$ne": True}, "created_at": {"$gte": since}}).sort("created_at", -1).to_list(5)
        return [{"id": str(t["_id"]), "amount": t.get("amount", 0), "lead_ref": t.get("lead_ref", ""), "description": t.get("description", ""), "created_at": t.get("created_at")} for t in rows]

    @r.post("/me/celebrations/seen")
    async def celebrations_seen(user: dict = Depends(get_current_user)):
        await db.transactions.update_many({"user_id": user["id"], "source": "lead_fund", "celebrated": {"$ne": True}}, {"$set": {"celebrated": True}})
        return {"ok": True}

    return r

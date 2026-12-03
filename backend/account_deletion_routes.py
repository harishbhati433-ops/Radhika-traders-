"""Account deletion requests (Google Play policy): in-app + public web form, admin approve/reject."""
import asyncio
from datetime import datetime, timezone
from html import escape

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field

PENDING = "pending"


class DeleteRequestIn(BaseModel):
    reason: str = Field("", max_length=500)


class PublicDeleteRequestIn(DeleteRequestIn):
    email: str = Field(..., min_length=5, max_length=120)
    mobile: str = Field(..., min_length=10, max_length=15)


class DecisionIn(BaseModel):
    note: str = Field("", max_length=300)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _pub(d: dict) -> dict:
    return {"id": str(d["_id"]), "status": d["status"], "reason": d.get("reason", ""), "source": d.get("source", "app"),
            "created_at": d["created_at"], "decided_at": d.get("decided_at"), "note": d.get("note", ""),
            "name": d.get("name", ""), "email": d.get("email", ""), "mobile": d.get("mobile", ""), "user_id": d.get("user_id"),
            "referral_code": d.get("referral_code", ""), "matched": bool(d.get("user_id"))}


def build_router(db, get_current_user, require_admin, admin_emails, send_email, wrap, notify_one, now_iso) -> APIRouter:
    r = APIRouter()

    async def _alert_admins(doc: dict):
        src = "the app" if doc.get("source") == "app" else "the website form"
        inner = (f"<h2 style='margin:0 0 8px'>Account deletion request</h2>"
                 f"<p><b>{escape(doc.get('name') or '—')}</b> ({escape(doc.get('email', ''))}, {escape(doc.get('mobile', ''))}) requested account deletion from {src}.</p>"
                 f"<p><b>Reason:</b> {escape(doc.get('reason') or '—')}</p>"
                 f"<p>Review it in Admin → Customers → <a href='https://www.radhikatraders.net/admin/account-deletions'>Account Deletions</a>.</p>")
        for to in await admin_emails():
            asyncio.create_task(send_email(to=to, subject="Account deletion request — " + (doc.get("name") or doc.get("email", "")), html=wrap("Account deletion request", inner)))

    @r.get("/account/delete-request")
    async def my_request(response: Response, user: dict = Depends(get_current_user)):
        response.headers["Cache-Control"] = "no-store"
        d = await db.account_deletion_requests.find_one({"user_id": user["id"], "status": PENDING})
        return _pub(d) if d else None

    @r.post("/account/delete-request", status_code=201)
    async def create_request(body: DeleteRequestIn, user: dict = Depends(get_current_user)):
        if user.get("role") != "customer":
            raise HTTPException(status_code=403, detail="Only partner accounts can be deleted here")
        if await db.account_deletion_requests.find_one({"user_id": user["id"], "status": PENDING}):
            raise HTTPException(status_code=409, detail="A deletion request is already pending")
        doc = {"user_id": user["id"], "name": user.get("name", ""), "email": user.get("email", ""), "mobile": user.get("mobile", ""),
               "referral_code": user.get("referral_code", ""), "reason": body.reason.strip(), "source": "app", "status": PENDING, "created_at": _now()}
        res = await db.account_deletion_requests.insert_one(doc)
        doc["_id"] = res.inserted_id
        await notify_one({"user_id": user["id"], "title": "Deletion request received", "body": "We will process it within 7 working days. You can cancel from Profile until then.", "link": "/app/profile", "type": "account", "read": False, "created_at": now_iso()})
        await _alert_admins(doc)
        return _pub(doc)

    @r.delete("/account/delete-request")
    async def cancel_request(user: dict = Depends(get_current_user)):
        res = await db.account_deletion_requests.update_one({"user_id": user["id"], "status": PENDING}, {"$set": {"status": "cancelled", "decided_at": _now()}})
        if not res.modified_count:
            raise HTTPException(status_code=404, detail="No pending request")
        return {"ok": True}

    @r.post("/account/delete-request/public", status_code=201)
    async def create_public(body: PublicDeleteRequestIn):
        email = body.email.strip().lower()
        mobile = "".join(ch for ch in body.mobile if ch.isdigit())[-10:]
        if "@" not in email or len(mobile) != 10:
            raise HTTPException(status_code=400, detail="Enter a valid email and 10-digit mobile")
        u = await db.users.find_one({"email": email, "role": "customer"}, {"name": 1, "mobile": 1, "referral_code": 1})
        matched = bool(u and "".join(ch for ch in str(u.get("mobile", "")) if ch.isdigit())[-10:] == mobile)
        if matched and await db.account_deletion_requests.find_one({"user_id": str(u["_id"]), "status": PENDING}):
            return {"ok": True, "message": "A deletion request is already pending for this account."}
        doc = {"user_id": str(u["_id"]) if matched else None, "name": u.get("name", "") if matched else "", "email": email, "mobile": mobile,
               "referral_code": u.get("referral_code", "") if matched else "", "reason": body.reason.strip(), "source": "web", "status": PENDING, "created_at": _now()}
        await db.account_deletion_requests.insert_one(doc)
        await _alert_admins(doc)
        return {"ok": True, "message": "Request received. We will verify and process it within 7 working days."}

    @r.get("/admin/account-deletions")
    async def admin_list(response: Response, admin: dict = Depends(require_admin)):
        response.headers["Cache-Control"] = "no-store"
        rows = await db.account_deletion_requests.find({}).sort("created_at", -1).to_list(500)
        return [_pub(d) for d in rows]

    async def _get(rid: str) -> dict:
        d = ObjectId.is_valid(rid) and await db.account_deletion_requests.find_one({"_id": ObjectId(rid)})
        if not d:
            raise HTTPException(status_code=404, detail="Request not found")
        if d["status"] != PENDING:
            raise HTTPException(status_code=409, detail=f"Request already {d['status']}")
        return d

    @r.post("/admin/account-deletions/{rid}/approve")
    async def approve(rid: str, body: DecisionIn, admin: dict = Depends(require_admin)):
        d = await _get(rid)
        if not d.get("user_id"):
            raise HTTPException(status_code=400, detail="No matching customer account — reject or handle manually")
        uid = d["user_id"]
        reason = body.note.strip() or "Deleted at the customer's request"
        hist = {"status": "deleted", "reason": reason, "at": now_iso(), "by": admin.get("email")}
        await db.users.update_one({"_id": ObjectId(uid)}, {"$set": {"account_status": "deleted", "account_status_reason": reason, "account_status_at": now_iso(), "account_status_by": admin["id"],
                                                                     "kyc.pan": "", "kyc.aadhaar": "", "bank": {}, "push_subscriptions": []},
                                                            "$push": {"account_status_history": hist}})
        await db.account_deletion_requests.update_one({"_id": d["_id"]}, {"$set": {"status": "approved", "note": reason, "decided_at": _now(), "decided_by": admin.get("email")}})
        if d.get("email"):
            asyncio.create_task(send_email(to=d["email"], subject="Your Radhika Traders account has been closed",
                                           html=wrap("Account closed", f"<p>Hello {escape(d.get('name') or '')},</p><p>As requested, your Radhika Traders partner account has been closed and your KYC/bank details removed. Transaction records required by law are retained as described in our Privacy Policy.</p><p>Thank you for being with us.</p>")))
        return {"ok": True, "message": f"{d.get('name') or d.get('email')} account closed"}

    @r.post("/admin/account-deletions/{rid}/reject")
    async def reject(rid: str, body: DecisionIn, admin: dict = Depends(require_admin)):
        d = await _get(rid)
        note = body.note.strip()
        if not note:
            raise HTTPException(status_code=400, detail="Please write a note for the customer")
        await db.account_deletion_requests.update_one({"_id": d["_id"]}, {"$set": {"status": "rejected", "note": note, "decided_at": _now(), "decided_by": admin.get("email")}})
        if d.get("user_id"):
            await notify_one({"user_id": d["user_id"], "title": "Deletion request on hold", "body": note, "link": "/app/profile", "type": "account", "read": False, "created_at": now_iso()})
        if d.get("email"):
            asyncio.create_task(send_email(to=d["email"], subject="About your account deletion request", html=wrap("Deletion request on hold", f"<p>Hello {escape(d.get('name') or '')},</p><p>We could not complete your account deletion request yet:</p><p><b>{escape(note)}</b></p><p>Reply to this email or contact support if you have questions.</p>")))
        return {"ok": True}

    return r

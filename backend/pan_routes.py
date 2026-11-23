"""PAN Card apply links for customers (Instant e-PAN / NSDL Protean) + admin list of who tried."""
from datetime import datetime, timezone

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field

PROVIDERS = {
    "epan": {"label": "Free Instant e-PAN (Income Tax)", "url": "https://eportal.incometax.gov.in/iec/foservices/#/pre-login/instant-e-pan"},
    "nsdl": {"label": "NSDL (Protean) PAN Apply", "url": "https://www.onlineservices.proteantech.in/paam/endUserRegisterContact.html"},
}


class PanClickIn(BaseModel):
    provider: str


class PanLeadIn(PanClickIn):
    name: str = Field(..., min_length=1, max_length=80)
    mobile: str = Field(..., min_length=10, max_length=15)


def build_router(db, get_current_user, require_admin) -> APIRouter:
    r = APIRouter()

    @r.get("/pan/links")
    async def pan_links(user: dict = Depends(get_current_user)):
        return [{"key": k, **v} for k, v in PROVIDERS.items()]

    @r.get("/pan/links/public")
    async def pan_links_public(response: Response):
        response.headers["Cache-Control"] = "public, max-age=3600"
        return [{"key": k, **v} for k, v in PROVIDERS.items()]

    @r.post("/pan/click/public", status_code=202)
    async def pan_click_public(body: PanLeadIn):
        if body.provider not in PROVIDERS:
            raise HTTPException(status_code=400, detail="Unknown provider")
        name = " ".join(body.name.split())
        mobile = "".join(ch for ch in body.mobile if ch.isdigit())[-10:]
        if len(name) < 2:
            raise HTTPException(status_code=400, detail="Please enter your name")
        if len(mobile) != 10 or mobile[0] not in "6789":
            raise HTTPException(status_code=400, detail="Enter a valid 10-digit mobile number")
        now = datetime.now(timezone.utc).isoformat()
        await db.pan_attempts.update_one({"user_id": f"guest:{mobile}"}, {"$set": {"last_at": now, "last_provider": body.provider, "guest_name": name, "guest_mobile": mobile}, "$setOnInsert": {"first_at": now}, "$inc": {"count": 1, f"by.{body.provider}": 1}}, upsert=True)
        return {"ok": True}

    @r.post("/pan/click", status_code=202)
    async def pan_click(body: PanClickIn, user: dict = Depends(get_current_user)):
        if body.provider not in PROVIDERS:
            raise HTTPException(status_code=400, detail="Unknown provider")
        now = datetime.now(timezone.utc).isoformat()
        await db.pan_attempts.update_one({"user_id": user["id"]}, {"$set": {"last_at": now, "last_provider": body.provider}, "$setOnInsert": {"first_at": now}, "$inc": {"count": 1, f"by.{body.provider}": 1}}, upsert=True)
        return {"ok": True}

    @r.get("/admin/pan-attempts")
    async def pan_attempts(response: Response, admin: dict = Depends(require_admin)):
        response.headers["Cache-Control"] = "no-store"
        rows = await db.pan_attempts.find({}, {"_id": 0}).sort("last_at", -1).to_list(2000)
        ids = [ObjectId(x["user_id"]) for x in rows if ObjectId.is_valid(x["user_id"])]
        users = {str(u["_id"]): u for u in await db.users.find({"_id": {"$in": ids}}, {"name": 1, "mobile": 1}).to_list(2000)}
        out = []
        for x in rows:
            guest = x["user_id"].startswith("guest:")
            u = users.get(x["user_id"])
            if not u and not guest:
                continue
            out.append({"user_id": x["user_id"], "name": x.get("guest_name", "") if guest else u.get("name", "—"), "mobile": x.get("guest_mobile", "") if guest else u.get("mobile", ""),
                        "source": "homepage" if guest else "customer", "last_at": x["last_at"], "count": x.get("count", 1),
                        "providers": [PROVIDERS[k]["label"].split(" (")[0] for k in (x.get("by") or {}) if k in PROVIDERS]})
        return out

    return r

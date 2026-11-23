"""PAN Card apply links for customers (Instant e-PAN / NSDL Protean) + admin list of who tried."""
from datetime import datetime, timezone, timedelta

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

    @r.get("/admin/pan-attempts/export")
    async def pan_attempts_export(format: str = "xlsx", date_from: str = "", date_to: str = "", q: str = "", admin: dict = Depends(require_admin)):
        import csv, io
        from fastapi.responses import StreamingResponse
        rows = await pan_attempts(Response(), admin)
        ist = timezone(timedelta(hours=5, minutes=30))
        fmt = lambda s: datetime.fromisoformat(s).astimezone(ist).strftime("%d-%m-%Y %H:%M") if s else ""
        day = lambda s: datetime.fromisoformat(s).astimezone(ist).strftime("%Y-%m-%d") if s else ""
        ql = q.strip().lower()
        rows = [x for x in rows if (not date_from or day(x["last_at"]) >= date_from) and (not date_to or day(x["last_at"]) <= date_to)
                and (not ql or ql in x["name"].lower() or ql in x["mobile"])]
        cols = ["Name", "Mobile", "Source", "Tried", "Times", "Last (IST)"]
        data = [{"Name": x["name"], "Mobile": x["mobile"], "Source": "Homepage visitor" if x["source"] == "homepage" else "Customer", "Tried": ", ".join(x["providers"]), "Times": x["count"], "Last (IST)": fmt(x["last_at"])} for x in rows]
        label = f"{date_from or 'start'}_to_{date_to or 'today'}" if (date_from or date_to) else datetime.now(ist).strftime("%d-%m-%Y")
        fname = f"pan_attempts_{label}"
        hdrs = {"X-Row-Count": str(len(data))}
        if format == "csv":
            sio = io.StringIO()
            wr = csv.DictWriter(sio, fieldnames=cols)
            wr.writeheader(); wr.writerows(data)
            return Response(content=("\ufeff" + sio.getvalue()).encode("utf-8"), media_type="text/csv", headers={**hdrs, "Content-Disposition": f"attachment; filename={fname}.csv"})
        from xlsx_util import xlsx_bytes
        return StreamingResponse(xlsx_bytes(data, cols, sheet="PAN Attempts"), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={**hdrs, "Content-Disposition": f"attachment; filename={fname}.xlsx"})

    return r

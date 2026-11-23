"""Homepage key numbers (Paid to Partners / Turnover / Years) — admin-editable with change history."""
from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field

DEFAULT_STATS = [
    {"key": "paid", "value": "₹75L+", "label": "Paid to Partners"},
    {"key": "turnover", "value": "₹1Cr+", "label": "Annual Business Turnover"},
    {"key": "years", "value": "7+", "label": "Years in the Market"},
]
KEYS = [s["key"] for s in DEFAULT_STATS]


class StatIn(BaseModel):
    key: str = Field(..., pattern="^(paid|turnover|years)$")
    value: str = Field(..., min_length=1, max_length=20)
    label: str = Field(..., min_length=1, max_length=40)


class StatsIn(BaseModel):
    stats: List[StatIn] = Field(..., min_length=3, max_length=3)


def build_router(db, require_admin, log_activity) -> APIRouter:
    r = APIRouter()

    async def current() -> list:
        doc = await db.settings.find_one({"key": "home_stats"}, {"_id": 0, "stats": 1}) or {}
        saved = {s["key"]: s for s in doc.get("stats", [])}
        return [{**d, **saved.get(d["key"], {})} for d in DEFAULT_STATS]

    @r.get("/home-stats/public")
    async def public_stats(response: Response):
        response.headers["Cache-Control"] = "no-store"
        return await current()

    @r.get("/admin/home-stats")
    async def admin_stats(response: Response, admin: dict = Depends(require_admin)):
        response.headers["Cache-Control"] = "no-store"
        history = await db.home_stats_history.find({}, {"_id": 0}).sort("at", -1).to_list(50)
        return {"stats": await current(), "history": history}

    @r.put("/admin/home-stats")
    async def admin_update(body: StatsIn, request: Request, admin: dict = Depends(require_admin)):
        old = {s["key"]: s for s in await current()}
        new = {s.key: {"key": s.key, "value": " ".join(s.value.split()), "label": " ".join(s.label.split())} for s in body.stats}
        changes = [{"key": k, "field": f, "old": old[k][f], "new": new[k][f]} for k in KEYS for f in ("value", "label") if old[k][f] != new[k][f]]
        now = datetime.now(timezone.utc).isoformat()
        if changes:
            await db.settings.update_one({"key": "home_stats"}, {"$set": {"stats": [new[k] for k in KEYS], "updated_at": now, "updated_by": admin.get("name", "")}}, upsert=True)
            await db.home_stats_history.insert_one({"at": now, "by": admin.get("name", ""), "by_email": admin.get("email", ""), "changes": changes})
            await log_activity(admin, "home_stats_updated", request, entity_type="home_stats", entity_id="home_stats", entity_label="Homepage key numbers",
                               status="updated", detail=" · ".join(f"{c['key']}.{c['field']}: {c['old']} → {c['new']}" for c in changes))
        history = await db.home_stats_history.find({}, {"_id": 0}).sort("at", -1).to_list(50)
        return {"ok": True, "changed": len(changes), "stats": await current(), "history": history}

    return r

"""Stories (WhatsApp/Instagram style) — admin-managed + automatic live-campaign stories, 24h auto-expiry, real view tracking."""
import asyncio
import hmac
import logging
import os
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from bson import ObjectId
from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from pydantic import BaseModel, Field

from storage_service import put_object, delete_object, cache_object, is_cached

logger = logging.getLogger(__name__)


def warm_media(paths):
    """Pull story media into the local disk cache in the background so the first viewer gets instant playback."""
    def run():
        for p in paths:
            if p and not is_cached(p):
                try:
                    cache_object(p)
                except Exception as e:  # noqa: BLE001
                    logger.warning(f"warm_media failed for {p}: {e}")
    asyncio.get_event_loop().run_in_executor(None, run)
APP_NAME = "radhika-traders"
CATEGORIES = ("Radhika Updates", "Live Campaigns", "Offers", "Festival Updates", "Office Celebrations", "Other")
IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}
VIDEO_TYPES = {"video/mp4", "video/webm", "video/quicktime"}
MAX_IMAGE = 8 * 1024 * 1024
MAX_VIDEO = 20 * 1024 * 1024
EXPIRY_HOURS = 24
MEDIA_GRACE_DAYS = 7
VIEW_DEDUP_SECONDS = 30
REACTIONS = ("heart", "fire")

now = lambda: datetime.now(timezone.utc)
iso = lambda d: d.isoformat()


def _parse(s: Optional[str]) -> Optional[datetime]:
    if not s:
        return None
    d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


class StoryIn(BaseModel):
    title: str = Field("", max_length=80)
    caption: str = Field("", max_length=300)
    category: str = "Radhika Updates"
    media_type: str = "image"  # image | video | text
    media_path: str = ""
    media_url: str = ""
    thumb_path: str = ""
    thumb_url: str = ""
    bg_color: str = Field("#7c1d1d", max_length=16)
    font: str = Field("display", max_length=20)
    link: str = Field("", max_length=500)
    campaign_id: str = ""
    auto_expire: bool = True
    active: bool = True


def expires_at(s: dict) -> Optional[datetime]:
    if not s.get("auto_expire"):
        return None
    p = _parse(s.get("published_at"))
    return p + timedelta(hours=EXPIRY_HOURS) if p else None


def is_expired(s: dict, at: Optional[datetime] = None) -> bool:
    e = expires_at(s)
    return bool(e and e <= (at or now()))


def build_router(db, require_perm, get_current_user, log_activity, announce=None, extra_cleanup=None) -> APIRouter:
    r = APIRouter()
    manage = require_perm("campaigns", "edit")
    view_mgmt = require_perm("campaigns", "view")

    async def ensure_indexes():
        await db.stories.create_index([("kind", 1), ("campaign_id", 1)], unique=True, partialFilterExpression={"kind": "campaign"}, name="uniq_campaign_story")
        await db.stories.create_index([("active", 1), ("published_at", -1)])
        await db.story_views.create_index([("story_id", 1), ("user_id", 1)], unique=True)
        await db.story_views.create_index([("story_id", 1), ("viewed_at", -1)])
        await db.story_reactions.create_index([("story_id", 1), ("user_id", 1)], unique=True)

    asyncio.get_event_loop().create_task(ensure_indexes())
    last_sync = {"at": 0.0}

    # ---------- campaign sync (no duplicate media: campaign poster/logo referenced at read time) ----------
    async def sync_campaign_stories(force: bool = False):
        import time
        if not force and time.monotonic() - last_sync["at"] < 60:
            return
        last_sync["at"] = time.monotonic()
        live = await db.campaigns.find({"status": "live"}, {"_id": 1, "offer_name": 1, "updated_at": 1, "story_removed_at": 1}).to_list(500)
        live_ids = {str(c["_id"]) for c in live}
        for c in live:
            cid = str(c["_id"])
            if c.get("story_removed_at") and c["story_removed_at"] >= (c.get("updated_at") or ""):
                continue  # admin deleted this campaign's story; it comes back only if the campaign is edited/saved again
            try:
                res = await db.stories.update_one({"kind": "campaign", "campaign_id": cid},
                                                  {"$setOnInsert": {"kind": "campaign", "campaign_id": cid, "category": "Live Campaigns", "auto_expire": True, "active": True,
                                                                    "published_at": iso(now()), "created_at": iso(now()), "media_type": "image"}}, upsert=True)
            except Exception:  # concurrent insert lost the race on the unique index — the doc exists now
                res = None
            if res is None or res.upserted_id is None:
                # republish automatically when a paused campaign goes live again (new publish time → fresh 24h window)
                await db.stories.update_one({"kind": "campaign", "campaign_id": cid, "live_cycle": {"$ne": c.get("updated_at", "")}, "campaign_live": False},
                                            {"$set": {"published_at": iso(now())}})
            await db.stories.update_one({"kind": "campaign", "campaign_id": cid}, {"$set": {"campaign_live": True, "live_cycle": c.get("updated_at", "")}})
        await db.stories.update_many({"kind": "campaign", "campaign_id": {"$nin": list(live_ids)}, "campaign_live": {"$ne": False}}, {"$set": {"campaign_live": False}})

    def _campaign_fields(c: dict) -> dict:
        benefit = (c.get("customer_benefit") or c.get("banner_tagline") or "").strip()
        payout = c.get("payout_amount")
        return {"title": c.get("offer_name", ""), "caption": benefit or (f"Payout ₹{payout} · Live now" if payout else "Live campaign"),
                "media_url": c.get("poster_url") or c.get("logo_url") or "", "media_type": "image" if (c.get("poster_url") or c.get("logo_url")) else "text",
                "link": f"/campaign/{c.get('slug', '')}" if c.get("slug") else "/campaigns", "company": c.get("company", ""), "payout": payout, "logo_url": c.get("logo_url", ""),
                "slug": c.get("slug", ""), "has_lead_form": bool(c.get("has_lead_form"))}

    async def hydrate(stories: list) -> list:
        cids = [ObjectId(s["campaign_id"]) for s in stories if s.get("kind") == "campaign" and ObjectId.is_valid(s.get("campaign_id", ""))]
        camps = {str(c["_id"]): c for c in await db.campaigns.find({"_id": {"$in": cids}}, {"offer_name": 1, "customer_benefit": 1, "banner_tagline": 1, "payout_amount": 1, "poster_url": 1, "logo_url": 1, "slug": 1, "company": 1, "status": 1, "has_lead_form": 1}).to_list(500)} if cids else {}
        out = []
        for s in stories:
            d = {k: v for k, v in s.items() if k != "_id"}
            d["id"] = str(s["_id"])
            if s.get("kind") == "campaign":
                c = camps.get(s.get("campaign_id"))
                if not c:
                    continue
                d.update(_campaign_fields(c))
                d["campaign_live"] = c.get("status") == "live"
            e = expires_at(s)
            d["expires_at"] = iso(e) if e else None
            d["expired"] = is_expired(s)
            d["visible"] = bool(d.get("active")) and not d["expired"] and (d.get("kind") != "campaign" or d.get("campaign_live"))
            out.append(d)
        return out

    # ---------- customer ----------
    @r.get("/stories")
    async def list_stories(user: dict = Depends(get_current_user)):
        await sync_campaign_stories()
        cutoff = iso(now() - timedelta(hours=EXPIRY_HOURS))
        flt = {"active": True, "$and": [{"$or": [{"auto_expire": {"$ne": True}}, {"published_at": {"$gte": cutoff}}]},
                                        {"$or": [{"kind": {"$ne": "campaign"}}, {"campaign_live": True}]}]}
        docs = await db.stories.find(flt, {"viewers": 0}).sort("published_at", -1).to_list(100)
        items = [s for s in await hydrate(docs) if s["visible"]]
        warm_media([s.get("media_path") for s in items if s.get("media_type") == "video"])
        seen = {v["story_id"] for v in await db.story_views.find({"user_id": user["id"], "story_id": {"$in": [s["id"] for s in items]}}, {"story_id": 1}).to_list(200)}
        mine = {x["story_id"]: x["emoji"] for x in await db.story_reactions.find({"user_id": user["id"], "story_id": {"$in": [s["id"] for s in items]}}, {"story_id": 1, "emoji": 1}).to_list(200)}
        public_keys = ("id", "kind", "title", "caption", "category", "media_type", "media_url", "thumb_url", "bg_color", "font", "link", "published_at", "expires_at", "company", "payout", "logo_url", "campaign_id")
        return [{**{k: s.get(k) for k in public_keys}, "seen": s["id"] in seen, "my_reaction": mine.get(s["id"])} for s in items]

    class ReactIn(BaseModel):
        emoji: Optional[str] = None  # "heart" | "fire" | None (remove)

    @r.post("/stories/{sid}/react")
    async def react(sid: str, body: ReactIn, user: dict = Depends(get_current_user)):
        if user.get("role") != "customer" or not ObjectId.is_valid(sid):
            raise HTTPException(status_code=403, detail="Only customers can react")
        if body.emoji is not None and body.emoji not in REACTIONS:
            raise HTTPException(status_code=400, detail="Invalid reaction")
        s = await db.stories.find_one({"_id": ObjectId(sid), "active": True}, {"auto_expire": 1, "published_at": 1})
        if not s or is_expired(s):
            raise HTTPException(status_code=404, detail="Story not found")
        key = {"story_id": sid, "user_id": user["id"]}
        if body.emoji is None:
            await db.story_reactions.delete_one(key)
        else:
            await db.story_reactions.update_one(key, {"$set": {"emoji": body.emoji, "reacted_at": iso(now()), "user_name": user.get("name", "")}}, upsert=True)
        return {"ok": True, "my_reaction": body.emoji}

    @r.post("/stories/{sid}/view", status_code=202)
    async def record_view(sid: str, user: dict = Depends(get_current_user)):
        if user.get("role") != "customer" or not ObjectId.is_valid(sid):
            return {"ok": False}
        s = await db.stories.find_one({"_id": ObjectId(sid), "active": True}, {"auto_expire": 1, "published_at": 1})
        if not s or is_expired(s):
            return {"ok": False}
        t = now()
        prev = await db.story_views.find_one({"story_id": sid, "user_id": user["id"]}, {"viewed_at": 1})
        if prev and (t - _parse(prev["viewed_at"])).total_seconds() < VIEW_DEDUP_SECONDS:
            return {"ok": True, "deduped": True}
        await db.story_views.update_one({"story_id": sid, "user_id": user["id"]},
                                        {"$set": {"viewed_at": iso(t), "user_name": user.get("name", ""), "avatar_url": user.get("avatar_url", "")},
                                         "$inc": {"count": 1}, "$setOnInsert": {"first_viewed_at": iso(t)}}, upsert=True)
        return {"ok": True}

    # ---------- admin ----------
    async def _stats(ids: list) -> dict:
        agg = await db.story_views.aggregate([{"$match": {"story_id": {"$in": ids}}}, {"$group": {"_id": "$story_id", "unique": {"$sum": 1}, "total": {"$sum": "$count"}}}]).to_list(500)
        out = {a["_id"]: {"total_views": a["total"], "unique_viewers": a["unique"], "hearts": 0, "fires": 0, "shares": 0, "shares_by": {}} for a in agg}
        ragg = await db.story_reactions.aggregate([{"$match": {"story_id": {"$in": ids}}}, {"$group": {"_id": {"s": "$story_id", "e": "$emoji"}, "n": {"$sum": 1}}}]).to_list(1000)
        for a in ragg:
            d = out.setdefault(a["_id"]["s"], {"total_views": 0, "unique_viewers": 0, "hearts": 0, "fires": 0, "shares": 0, "shares_by": {}})
            d["hearts" if a["_id"]["e"] == "heart" else "fires"] += a["n"]
        sagg = await db.story_shares.aggregate([{"$match": {"story_id": {"$in": ids}}}, {"$group": {"_id": {"s": "$story_id", "p": "$platform"}, "n": {"$sum": 1}}}]).to_list(2000)
        for a in sagg:
            d = out.setdefault(a["_id"]["s"], {"total_views": 0, "unique_viewers": 0, "hearts": 0, "fires": 0, "shares": 0, "shares_by": {}})
            d["shares"] += a["n"]
            d["shares_by"][a["_id"]["p"]] = a["n"]
        return out

    EMPTY_STATS = {"total_views": 0, "unique_viewers": 0, "hearts": 0, "fires": 0, "shares": 0, "shares_by": {}}

    SHARE_PLATFORMS = {"whatsapp", "instagram", "facebook", "telegram", "download", "copy", "native"}

    class ShareIn(BaseModel):
        platform: str = Field(..., max_length=20)

    @r.post("/stories/{sid}/share", status_code=202)
    async def share_story(sid: str, body: ShareIn, user: dict = Depends(get_current_user)):
        p = body.platform.lower()
        if p not in SHARE_PLATFORMS or not ObjectId.is_valid(sid):
            raise HTTPException(status_code=400, detail="Unknown share platform")
        await db.story_shares.insert_one({"story_id": sid, "user_id": user["id"], "platform": p, "at": iso(now())})
        return {"ok": True}

    @r.get("/stories/{sid}/public")
    async def public_story(sid: str, ref: Optional[str] = None):
        return await _public_payload(sid, ref)

    async def _public_payload(sid: str, ref: Optional[str]):
        """Logged-out landing for shared stories: the story + the sharer's referral so the visitor becomes their lead."""
        if not ObjectId.is_valid(sid):
            raise HTTPException(status_code=404, detail="Story not found")
        doc = await db.stories.find_one({"_id": ObjectId(sid), "active": True}, {"viewers": 0})
        items = await hydrate([doc]) if doc else []
        if not items or not items[0]["visible"]:
            raise HTTPException(status_code=404, detail="This story has expired or is no longer available.")
        s = items[0]
        public_keys = ("id", "kind", "title", "caption", "category", "media_type", "media_url", "thumb_url", "bg_color", "font", "link", "published_at", "company", "payout", "logo_url", "slug", "has_lead_form")
        out = {k: s.get(k) for k in public_keys}
        out["referrer"] = None
        if ref:
            u = await db.users.find_one({"referral_code": ref, "role": "customer", "account_status": {"$nin": ["disabled", "deleted"]}}, {"name": 1, "referral_code": 1})
            if u:
                out["referrer"] = {"name": (u.get("name") or "").split(" ")[0], "code": u["referral_code"]}
        return out

    # ---- Shared-link preview card (WhatsApp / Instagram / Facebook / Telegram unfurl this; humans are redirected to the app page) ----
    BOT_UA = ("whatsapp", "facebookexternalhit", "facebot", "twitterbot", "telegrambot", "linkedinbot", "slackbot", "discordbot", "pinterest", "applebot", "skypeuripreview", "vkshare", "embedly", "iframely", "googlebot", "bingbot", "snapchat", "instagram")
    og_cache: dict = {}

    def _base(request: Request) -> str:
        host = request.headers.get("x-forwarded-host") or request.headers.get("host") or ""
        return f"{request.headers.get('x-forwarded-proto', 'https')}://{host}"

    def _abs(base: str, url: str) -> str:
        return url if url.startswith("http") else f"{base}{url if url.startswith('/') else '/api/files/' + url}"

    def _esc(s: str) -> str:
        from html import escape
        return escape(s or "", quote=True)

    @r.get("/s/{sid}", include_in_schema=False)
    async def share_card(sid: str, request: Request, ref: Optional[str] = None):
        base = _base(request)
        spa = f"{base}/s/{sid}" + (f"?ref={ref}" if ref else "")
        ua = (request.headers.get("user-agent") or "").lower()
        if not any(b in ua for b in BOT_UA):
            return RedirectResponse(spa, status_code=302)
        try:
            s = await _public_payload(sid, ref)
        except HTTPException:
            s = {"title": "Radhika Traders", "caption": "Yeh story expire ho gayi hai — latest offers dekhein.", "media_type": "text", "media_url": "", "thumb_url": ""}
        title = s.get("title") or "Radhika Traders"
        payout = f" · Payout ₹{s['payout']}" if s.get("payout") else ""
        desc = (s.get("caption") or "Trusted Partner for Financial Growth — ₹0 investment, genuine campaigns, on-time payouts.")[:200] + payout
        img = f"{base}/api/stories/{sid}/og.jpg"
        video = _abs(base, s["media_url"]) if s.get("media_type") == "video" and s.get("media_url") else ""
        vtype = "video/webm" if video.lower().endswith(".webm") else "video/mp4"
        video_tags = (f'<meta property="og:type" content="video.other"><meta property="og:video" content="{_esc(video)}"><meta property="og:video:secure_url" content="{_esc(video)}">'
                      f'<meta property="og:video:type" content="{vtype}"><meta property="og:video:width" content="720"><meta property="og:video:height" content="1280">'
                      f'<meta name="twitter:card" content="player"><meta name="twitter:player:stream" content="{_esc(video)}">') if video else '<meta property="og:type" content="article"><meta name="twitter:card" content="summary_large_image">'
        html = f"""<!doctype html><html lang="hi"><head><meta charset="utf-8"><title>{_esc(title)} — Radhika Traders</title>
<meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex">
<meta property="og:site_name" content="Radhika Traders"><meta property="og:title" content="{_esc(title)}"><meta property="og:description" content="{_esc(desc)}">
<meta property="og:url" content="{_esc(spa)}"><meta property="og:image" content="{_esc(img)}"><meta property="og:image:secure_url" content="{_esc(img)}"><meta property="og:image:type" content="image/jpeg"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta name="twitter:title" content="{_esc(title)}"><meta name="twitter:description" content="{_esc(desc)}"><meta name="twitter:image" content="{_esc(img)}">{video_tags}
<link rel="canonical" href="{_esc(spa)}"><meta http-equiv="refresh" content="0;url={_esc(spa)}"></head>
<body style="font-family:system-ui;background:#0B0F17;color:#fff;display:grid;place-items:center;min-height:100vh;margin:0"><a href="{_esc(spa)}" style="color:#fde68a">Open story →</a><script>location.replace({spa!r})</script></body></html>"""
        return HTMLResponse(html, headers={"Cache-Control": "public, max-age=300"})

    @r.get("/stories/{sid}/og.jpg", include_in_schema=False)
    async def og_image(sid: str):
        """1200×630 JPEG for link previews: image story → letterboxed photo; video → its thumbnail; text → branded card in the story colour."""
        if sid in og_cache:
            return Response(og_cache[sid], media_type="image/jpeg", headers={"Cache-Control": "public, max-age=3600"})
        doc = await db.stories.find_one({"_id": ObjectId(sid)}, {"media_path": 1, "thumb_path": 1, "media_type": 1, "bg_color": 1, "campaign_id": 1, "kind": 1}) if ObjectId.is_valid(sid) else None
        src_path = ""
        if doc:
            src_path = doc.get("thumb_path") if doc.get("media_type") == "video" else doc.get("media_path") if doc.get("media_type") == "image" else ""
            if not src_path and doc.get("kind") == "campaign" and doc.get("campaign_id"):
                c = await db.campaigns.find_one({"_id": ObjectId(doc["campaign_id"])}, {"poster_url": 1, "logo_url": 1})
                for u in ((c or {}).get("poster_url"), (c or {}).get("logo_url")):
                    if u and u.startswith("/api/files/"):
                        src_path = u[len("/api/files/"):]; break
        data = await asyncio.to_thread(_render_og, src_path, (doc or {}).get("bg_color") or "#7f1d1d")
        if len(og_cache) > 60:
            og_cache.clear()
        og_cache[sid] = data
        return Response(data, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=3600"})

    def _render_og(src_path: str, bg: str) -> bytes:
        from io import BytesIO
        from PIL import Image, ImageDraw, ImageFilter
        W, H = 1200, 630
        try:
            r_, g_, b_ = tuple(int(bg.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
        except Exception:
            r_, g_, b_ = (127, 29, 29)
        canvas = Image.new("RGB", (W, H), (r_, g_, b_))
        photo = None
        if src_path:
            try:
                photo = Image.open(cache_object(src_path)).convert("RGB")
            except Exception as e:  # noqa: BLE001
                logger.warning(f"og image source failed {src_path}: {e}")
        if photo is not None:
            blur = photo.copy(); blur.thumbnail((W, W)); blur = blur.resize((W, H)).filter(ImageFilter.GaussianBlur(28))
            canvas.paste(Image.blend(blur, Image.new("RGB", (W, H), (11, 15, 23)), 0.45), (0, 0))
            fg = photo.copy(); fg.thumbnail((W - 80, H - 40))
            canvas.paste(fg, ((W - fg.width) // 2, (H - fg.height) // 2))
        else:
            d = ImageDraw.Draw(canvas, "RGBA")
            for i in range(6):
                d.ellipse([120 + i * 190, 60 + (i % 2) * 320, 420 + i * 190, 360 + (i % 2) * 320], fill=(255, 255, 255, 14))
            try:
                logo = Image.open("/app/frontend/public/images/logo-full.jpeg").convert("RGB"); logo.thumbnail((640, 220))
                canvas.paste(logo, ((W - logo.width) // 2, (H - logo.height) // 2 - 40))
            except Exception:  # noqa: BLE001
                pass
            d.rounded_rectangle([W // 2 - 220, H - 150, W // 2 + 220, H - 70], radius=40, fill=(251, 191, 36, 255))
            try:
                from PIL import ImageFont
                font = ImageFont.truetype("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf", 34)
            except Exception:  # noqa: BLE001
                font = None
            d.text((W // 2, H - 110), "TAP TO VIEW STORY", fill=(11, 15, 23), anchor="mm", font=font)
        out = BytesIO()
        canvas.save(out, "JPEG", quality=82, optimize=True)
        return out.getvalue()

    @r.get("/admin/stories")
    async def admin_list(_: dict = Depends(view_mgmt)):
        await sync_campaign_stories(force=True)
        docs = await db.stories.find({}).sort([("created_at", -1)]).to_list(300)
        items = await hydrate(docs)
        stats = await _stats([s["id"] for s in items])
        for s in items:
            s.update(stats.get(s["id"], EMPTY_STATS))
        return {"manual": [s for s in items if s["kind"] != "campaign"], "campaign": [s for s in items if s["kind"] == "campaign"], "categories": list(CATEGORIES)}

    @r.post("/admin/stories/upload")
    async def upload_media(request: Request, file: UploadFile = File(...), _: dict = Depends(manage)):
        ct = (file.content_type or "").lower()
        if ct not in IMAGE_TYPES and ct not in VIDEO_TYPES:
            raise HTTPException(status_code=400, detail="Only JPG, PNG, WEBP, GIF images or MP4/WEBM videos are allowed")
        is_video = ct in VIDEO_TYPES
        limit = MAX_VIDEO if is_video else MAX_IMAGE
        data = bytearray()
        while chunk := await file.read(1024 * 1024):
            data.extend(chunk)
            if len(data) > limit:
                raise HTTPException(status_code=413, detail=f"File too large — max {limit // (1024 * 1024)} MB")
        data = bytes(data)
        if is_video:
            ext, out, out_ct = ("webm" if "webm" in ct else "mp4"), data, ("video/webm" if "webm" in ct else "video/mp4")
        else:
            out, ext, out_ct = await asyncio.to_thread(_to_webp, data, ct), "webp", "image/webp"
            if out is None:
                out, ext, out_ct = data, (ct.split("/")[-1].replace("jpeg", "jpg")), ct
        path = f"{APP_NAME}/stories/{uuid.uuid4().hex}.{ext}"
        res = await asyncio.to_thread(put_object, path, out, out_ct)
        await db.files.insert_one({"storage_path": res["path"], "original_filename": file.filename, "content_type": out_ct, "size": len(out), "is_deleted": False, "created_at": iso(now()), "purpose": "story"})
        return {"path": res["path"], "url": f"/api/files/{res['path']}", "media_type": "video" if is_video else "image", "size": len(out)}

    @r.post("/admin/stories", status_code=201)
    async def create_story(body: StoryIn, request: Request, background: BackgroundTasks, admin: dict = Depends(manage)):
        if body.category not in CATEGORIES:
            raise HTTPException(status_code=400, detail="Invalid category")
        if body.media_type in ("image", "video") and not body.media_url:
            raise HTTPException(status_code=400, detail="Please upload a photo or video first")
        if body.media_type == "text" and not (body.title or body.caption):
            raise HTTPException(status_code=400, detail="Text story needs a title or caption")
        link = body.link
        if body.campaign_id and ObjectId.is_valid(body.campaign_id):
            c = await db.campaigns.find_one({"_id": ObjectId(body.campaign_id)}, {"slug": 1})
            link = f"/campaign/{c['slug']}" if c and c.get("slug") else link
        doc = {**body.model_dump(), "link": link, "kind": "manual", "published_at": iso(now()) if body.active else None, "created_at": iso(now()), "updated_at": iso(now()),
               "created_by": admin.get("name", ""), "campaign_live": None}
        res = await db.stories.insert_one(doc)
        if body.media_type == "video":
            warm_media([body.media_path])
        if body.active and announce:
            background.add_task(announce, {**doc, "id": str(res.inserted_id)})  # bell + push to every active customer the moment a story is published
        await log_activity(admin, "story_created", request, entity_type="story", entity_id=str(res.inserted_id), entity_label=body.title or body.caption[:40], detail=f"{body.media_type} · {body.category}")
        return (await hydrate([{**doc, "_id": res.inserted_id}]))[0]

    class StoryPatch(BaseModel):
        title: Optional[str] = Field(None, max_length=80)
        caption: Optional[str] = Field(None, max_length=300)
        category: Optional[str] = None
        media_type: Optional[str] = None
        media_path: Optional[str] = None
        media_url: Optional[str] = None
        thumb_path: Optional[str] = None
        thumb_url: Optional[str] = None
        bg_color: Optional[str] = Field(None, max_length=16)
        font: Optional[str] = Field(None, max_length=20)
        link: Optional[str] = Field(None, max_length=500)
        auto_expire: Optional[bool] = None
        active: Optional[bool] = None
        republish: Optional[bool] = None

    @r.put("/admin/stories/{sid}")
    async def update_story(sid: str, body: StoryPatch, request: Request, background: BackgroundTasks, admin: dict = Depends(manage)):
        if not ObjectId.is_valid(sid):
            raise HTTPException(status_code=404, detail="Story not found")
        s = await db.stories.find_one({"_id": ObjectId(sid)})
        if not s:
            raise HTTPException(status_code=404, detail="Story not found")
        upd = {k: v for k, v in body.model_dump(exclude_none=True).items() if k != "republish"}
        if s.get("kind") == "campaign":
            upd = {k: v for k, v in upd.items() if k in ("auto_expire", "active")}  # campaign stories mirror the campaign; only expiry/visibility are editable
        if body.republish or (body.active and not s.get("active")) or (body.republish is None and s.get("active") and is_expired(s) and "auto_expire" in upd):
            upd["published_at"] = iso(now())
            upd["active"] = True
        if "media_url" in upd and upd["media_url"] != s.get("media_url") and s.get("media_path"):
            await _delete_media(s["media_path"])
        if "thumb_url" in upd and upd["thumb_url"] != s.get("thumb_url") and s.get("thumb_path"):
            await _delete_media(s["thumb_path"])
        upd["updated_at"] = iso(now())
        await db.stories.update_one({"_id": s["_id"]}, {"$set": upd})
        if body.republish and s.get("kind") != "campaign" and announce:
            background.add_task(announce, {**s, **upd, "id": sid})
        await log_activity(admin, "story_updated", request, entity_type="story", entity_id=sid, entity_label=s.get("title", ""), detail=", ".join(sorted(upd)))
        fresh = await db.stories.find_one({"_id": s["_id"]})
        out = (await hydrate([fresh]))[0]
        out.update((await _stats([sid])).get(sid, EMPTY_STATS))
        return out

    async def _delete_media(path: str):
        if not path:
            return
        await db.files.update_one({"storage_path": path}, {"$set": {"is_deleted": True, "deleted_at": iso(now())}})
        try:
            await asyncio.to_thread(delete_object, path)
        except Exception as e:  # object may already be gone; DB flag already hides it
            logger.warning("story media delete failed for %s: %s", path, e)

    @r.delete("/admin/stories/{sid}")
    async def delete_story(sid: str, request: Request, admin: dict = Depends(manage)):
        if not ObjectId.is_valid(sid):
            raise HTTPException(status_code=404, detail="Story not found")
        s = await db.stories.find_one({"_id": ObjectId(sid)})
        if not s:
            raise HTTPException(status_code=404, detail="Story not found")
        if s.get("kind") == "campaign" and ObjectId.is_valid(s.get("campaign_id", "")):
            await db.campaigns.update_one({"_id": ObjectId(s["campaign_id"])}, {"$set": {"story_removed_at": iso(now())}})
        await db.stories.delete_one({"_id": s["_id"]})
        await db.story_views.delete_many({"story_id": sid})
        await db.story_reactions.delete_many({"story_id": sid})
        await _delete_media(s.get("media_path", ""))
        await _delete_media(s.get("thumb_path", ""))
        await log_activity(admin, "story_deleted", request, entity_type="story", entity_id=sid, entity_label=s.get("title", "") or s.get("campaign_id", ""), detail=s.get("kind", "manual"))
        return {"ok": True}

    @r.get("/admin/stories/{sid}/viewers")
    async def viewers(sid: str, q: str = "", page: int = 1, limit: int = 30, admin: dict = Depends(view_mgmt)):
        if not ObjectId.is_valid(sid):
            raise HTTPException(status_code=404, detail="Story not found")
        limit = max(1, min(limit, 100)); skip = (max(page, 1) - 1) * limit
        flt = {"story_id": sid}
        if q.strip():
            flt["user_name"] = {"$regex": q.strip(), "$options": "i"}
        total_docs = await db.story_views.count_documents({"story_id": sid})
        rows = await db.story_views.find(flt).sort("viewed_at", -1).skip(skip).limit(limit).to_list(limit)
        ids = [ObjectId(v["user_id"]) for v in rows if ObjectId.is_valid(v["user_id"])]
        users = {str(u["_id"]): u for u in await db.users.find({"_id": {"$in": ids}}, {"name": 1, "mobile": 1, "customer_id": 1, "avatar_url": 1, "referral_code": 1}).to_list(limit)} if ids else {}
        reactions = {x["user_id"]: x["emoji"] for x in await db.story_reactions.find({"story_id": sid, "user_id": {"$in": [v["user_id"] for v in rows]}}, {"user_id": 1, "emoji": 1}).to_list(limit)}
        show_mobile = admin.get("role") == "admin"
        items = []
        for v in rows:
            u = users.get(v["user_id"], {})
            items.append({"user_id": v["user_id"], "name": u.get("name") or v.get("user_name", ""), "customer_id": u.get("customer_id") or u.get("referral_code") or v["user_id"][-6:].upper(),
                          "avatar_url": u.get("avatar_url") or v.get("avatar_url") or "", "viewed_at": v["viewed_at"], "first_viewed_at": v.get("first_viewed_at"), "count": v.get("count", 1),
                          "mobile": (u.get("mobile") or "") if show_mobile else None, "reaction": reactions.get(v["user_id"])})
        stats = (await _stats([sid])).get(sid, EMPTY_STATS)
        filtered = await db.story_views.count_documents(flt) if q.strip() else total_docs
        return {**stats, "items": items, "page": page, "limit": limit, "filtered": filtered, "has_more": skip + len(items) < filtered}

    # ---------- cron: media cleanup for expired auto-expire stories (7-day grace so admin can republish) ----------
    async def cleanup():
        cutoff = now() - timedelta(days=MEDIA_GRACE_DAYS)
        cur = db.stories.find({"kind": "manual", "auto_expire": True, "media_path": {"$nin": ["", None]}, "media_deleted": {"$ne": True}}, {"published_at": 1, "auto_expire": 1, "media_path": 1, "thumb_path": 1})
        n = 0
        async for s in cur:
            if is_expired(s, cutoff):
                await _delete_media(s["media_path"])
                await db.stories.update_one({"_id": s["_id"]}, {"$set": {"media_deleted": True, "active": False, "media_url": "", "media_path": "", "thumb_url": "", "thumb_path": ""}})
                await _delete_media(s.get("thumb_path", ""))
                n += 1
        logger.info("stories cleanup: removed media of %d expired stories", n)
        if extra_cleanup:
            try:
                await extra_cleanup()
            except Exception as e:
                logger.warning("extra cleanup failed: %s", e)

    @r.post("/cron/stories-cleanup", status_code=202)
    async def cron_cleanup(request: Request, background: BackgroundTasks):
        secret = os.environ.get("WEBHOOK_CRON_SECRET", "")
        auth = request.headers.get("authorization", "")
        token = auth[7:] if auth.lower().startswith("bearer ") else ""
        if not secret or not token or not hmac.compare_digest(token, secret):
            raise HTTPException(status_code=401, detail="Unauthorized")
        background.add_task(cleanup)
        return {"accepted": True}

    r.sync_campaign_stories = sync_campaign_stories
    return r


def _to_webp(data: bytes, ct: str) -> Optional[bytes]:
    """Resize to max 1080x1920 and encode as WebP (lazy PIL import keeps idle RAM low)."""
    if ct == "image/gif":
        return None
    try:
        from io import BytesIO
        from PIL import Image, ImageOps
        im = Image.open(BytesIO(data))
        im = ImageOps.exif_transpose(im)
        im.thumbnail((1080, 1920))
        if im.mode not in ("RGB", "RGBA"):
            im = im.convert("RGBA" if "A" in im.getbands() else "RGB")
        buf = BytesIO()
        im.save(buf, "WEBP", quality=82, method=4)
        return buf.getvalue()
    except Exception as e:
        logger.warning("webp convert failed: %s", e)
        return None

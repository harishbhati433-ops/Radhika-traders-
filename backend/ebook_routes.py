"""Free Hindi e-book (बचत और निवेश गाइड): admin-editable content, cached branded PDF (PyMuPDF Story + Hind font), download tracking."""
import hashlib
import html
import os
from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from ebook_content import DEFAULT_EBOOK

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.path.join(HERE, "fonts")
OUT_DIR = os.path.join(HERE, "generated")
WEB = "www.radhikatraders.net"


class ChapterIn(BaseModel):
    title: str = Field(..., min_length=1, max_length=120)
    body: str = Field(..., min_length=1, max_length=6000)


class EbookIn(BaseModel):
    visible: bool = True
    worth: int = Field(499, ge=0, le=100000)
    title: str = Field(..., min_length=1, max_length=80)
    subtitle: str = Field("", max_length=200)
    founder_message: str = Field("", max_length=2500)
    chapters: List[ChapterIn] = Field(..., min_length=1, max_length=30)


def _esc(s: str) -> str:
    return html.escape(s or "")


def _body_html(body: str) -> str:
    out, items = [], []
    def flush():
        nonlocal items
        if items:
            out.append("<ul>" + "".join(f"<li>{_esc(i)}</li>" for i in items) + "</ul>"); items = []
    for block in body.replace("\r", "").split("\n"):
        line = block.strip()
        if not line:
            flush(); continue
        if line.startswith(("- ", "• ")):
            items.append(line[2:]); continue
        if len(line) > 2 and line[0].isdigit() and line[1] in ".)":
            items.append(line); continue
        flush()
        if line.lower().startswith(("टिप:", "सलाह:", "चेतावनी:")):
            out.append(f'<p class="tip">{_esc(line)}</p>')
        else:
            out.append(f"<p>{_esc(line)}</p>")
    flush()
    return "".join(out)


CSS = """
@font-face{font-family:hi;src:url(Hind-Regular.ttf);} @font-face{font-family:hi;font-weight:bold;src:url(Hind-Bold.ttf);}
body{font-family:hi;font-size:11.5pt;line-height:1.55;color:#1e293b;}
h1,h2,h3{font-family:hi;font-weight:bold;margin:0;}
p{margin:0 0 9pt 0;} ul{margin:0 0 9pt 16pt;padding:0;} li{margin-bottom:4pt;}
.page{page-break-before:always;}
.cover{background-color:#0B0F17;color:#fff;}
.cover-top{color:#FCD34D;font-size:10pt;letter-spacing:2pt;font-weight:bold;}
.cover-title{font-size:38pt;color:#fff;line-height:1.15;margin-top:18pt;}
.cover-sub{font-size:13pt;color:#cbd5e1;margin-top:14pt;}
.cover-brand{font-size:20pt;color:#EF4444;margin-top:40pt;}
.cover-tag{font-size:9pt;color:#FCD34D;letter-spacing:1.5pt;}
.cover-free{background-color:#DC2626;color:#fff;font-size:11pt;font-weight:bold;padding:6pt 10pt;}
.cover-worth{color:#FCD34D;font-size:10.5pt;font-weight:bold;}
.ch-no{color:#DC2626;font-size:10pt;font-weight:bold;letter-spacing:2pt;}
.ch-title{font-size:22pt;color:#0f172a;margin:4pt 0 14pt 0;border-bottom:2pt solid #FCD34D;padding-bottom:6pt;}
.tip{background-color:#FEF3C7;border-left:4pt solid #F59E0B;padding:6pt 8pt;color:#78350f;}
.msg{background-color:#FEF2F2;border-left:4pt solid #DC2626;padding:10pt 12pt;font-size:12pt;}
.toc li{margin-bottom:6pt;font-size:12pt;}
.sign{color:#991B1B;font-weight:bold;font-size:14pt;margin-top:12pt;}
.muted{color:#64748b;font-size:10pt;}
"""


def _render_pdf(e: dict, path: str) -> None:
    import pymupdf
    chapters = e["chapters"]
    parts = [
        '<div class="cover"><p class="cover-top">RADHIKA TRADERS प्रस्तुत करता है</p>'
        f'<h1 class="cover-title">{_esc(e["title"])}</h1><p class="cover-sub">{_esc(e["subtitle"])}</p>'
        '<p><span class="cover-free">100% FREE E-BOOK</span>' + (f'&nbsp;&nbsp;<span class="cover-worth">Worth ₹{int(e.get("worth", 0))} — FREE for Radhika Traders partners</span>' if int(e.get("worth", 0)) > 0 else "") + '</p>'
        '<p class="cover-brand">RADHIKA <span style="color:#FCD34D">TRADERS</span></p><p class="cover-tag">TRUSTED PARTNER FOR FINANCIAL GROWTH</p>'
        f'<p class="muted" style="color:#94a3b8">{WEB} · Harish Bhati, Founder</p></div>',
        '<div class="page"><p class="ch-no">संस्थापक का संदेश</p><h2 class="ch-title">आपके लिए दो शब्द</h2>'
        f'<div class="msg">{_body_html(e["founder_message"])}</div><p class="sign">— हरीश भाटी</p><p class="muted">Founder, Radhika Traders · {WEB}</p></div>',
        '<div class="page"><p class="ch-no">विषय-सूची</p><h2 class="ch-title">इस गाइड में क्या है</h2><ol class="toc">'
        + "".join(f"<li>{_esc(c['title'])}</li>" for c in chapters) + "</ol></div>",
    ]
    for i, c in enumerate(chapters, 1):
        parts.append(f'<div class="page"><p class="ch-no">अध्याय {i:02d}</p><h2 class="ch-title">{_esc(c["title"])}</h2>{_body_html(c["body"])}</div>')
    story = pymupdf.Story(html="<html><body>" + "".join(parts) + "</body></html>", archive=pymupdf.Archive(FONT_DIR), user_css=CSS)
    page_rect = pymupdf.paper_rect("a4")
    writer = pymupdf.DocumentWriter(path)
    # each top-level div starts on its own page: place() with a fresh device per block
    more, first = True, True
    while more:
        dev = writer.begin_page(page_rect)
        more, _ = story.place(page_rect + ((54, 90, -54, -70) if first else (54, 60, -54, -64)))
        first = False
        story.draw(dev)
        writer.end_page()
    writer.close()
    # cover background + footer/page numbers
    doc = pymupdf.open(path)
    doc[0].draw_rect(page_rect, color=None, fill=(0.043, 0.059, 0.09), overlay=False)
    for n, page in enumerate(doc):
        if n == 0:
            continue
        page.insert_font(fontname="hind", fontfile=os.path.join(FONT_DIR, "Hind-Regular.ttf"))
        page.draw_line((54, 802), (541, 802), color=(0.86, 0.86, 0.9), width=0.6)
        page.insert_text((54, 816), f"{e['title']}  ·  Radhika Traders  ·  {WEB}", fontname="hind", fontsize=8, color=(0.4, 0.45, 0.55))
        page.insert_text((520, 816), f"{n + 1}", fontname="hind", fontsize=8, color=(0.4, 0.45, 0.55))
    doc.save(path, incremental=True, encryption=pymupdf.PDF_ENCRYPT_KEEP)
    doc.close()


def build_router(db, get_current_user, require_admin, log_activity) -> APIRouter:
    r = APIRouter()
    os.makedirs(OUT_DIR, exist_ok=True)

    async def current() -> dict:
        doc = await db.settings.find_one({"key": "ebook"}, {"_id": 0, "key": 0}) or {}
        return {**DEFAULT_EBOOK, **doc}

    def pdf_path(e: dict) -> str:
        h = hashlib.sha1(repr([e["title"], e["subtitle"], e["founder_message"], e["chapters"], e.get("worth", 0)]).encode()).hexdigest()[:12]
        p = os.path.join(OUT_DIR, f"ebook_{h}.pdf")
        if not os.path.exists(p):
            tmp = p + ".tmp"
            try:
                _render_pdf(e, tmp)
                os.replace(tmp, p)
            except Exception:
                if os.path.exists(tmp): os.remove(tmp)
                raise
            for f in os.listdir(OUT_DIR):  # keep only the current build
                if f.startswith("ebook_") and f != os.path.basename(p):
                    try: os.remove(os.path.join(OUT_DIR, f))
                    except OSError: pass
        return p

    def meta(e: dict) -> dict:
        return {"visible": e["visible"], "worth": int(e.get("worth", 499)), "title": e["title"], "subtitle": e["subtitle"], "chapters": [c["title"] for c in e["chapters"]], "updated_at": e.get("updated_at")}

    @r.get("/ebook/public")
    async def ebook_public(response: Response):
        response.headers["Cache-Control"] = "no-store"
        return meta(await current())

    @r.get("/ebook/content")
    async def ebook_content(response: Response, user: dict = Depends(get_current_user)):
        response.headers["Cache-Control"] = "no-store"
        e = await current()
        if not e["visible"]:
            raise HTTPException(status_code=404, detail="E-book is not available right now")
        await db.ebook_downloads.update_one({"user_id": user["id"]}, {"$set": {"last_read_at": datetime.now(timezone.utc).isoformat(), "name": user.get("name", ""), "email": user.get("email", "")}, "$inc": {"reads": 1}}, upsert=True)
        return {**meta(e), "founder_message": e["founder_message"], "chapters": e["chapters"]}

    @r.get("/ebook/pdf")
    async def ebook_pdf(user: dict = Depends(get_current_user)):
        e = await current()
        if not e["visible"]:
            raise HTTPException(status_code=404, detail="E-book is not available right now")
        path = pdf_path(e)
        now = datetime.now(timezone.utc).isoformat()
        await db.ebook_downloads.update_one({"user_id": user["id"]}, {"$set": {"last_at": now, "name": user.get("name", ""), "email": user.get("email", "")}, "$setOnInsert": {"first_at": now}, "$inc": {"count": 1}}, upsert=True)
        return FileResponse(path, media_type="application/pdf", filename="Bachat-aur-Nivesh-Guide-Radhika-Traders.pdf", headers={"Cache-Control": "no-store"})

    @r.get("/admin/ebook")
    async def admin_ebook(response: Response, admin: dict = Depends(require_admin)):
        response.headers["Cache-Control"] = "no-store"
        e = await current()
        total = await db.ebook_downloads.count_documents({"count": {"$gt": 0}})
        agg = await db.ebook_downloads.aggregate([{"$group": {"_id": None, "n": {"$sum": "$count"}}}]).to_list(1)
        recent = await db.ebook_downloads.find({}, {"_id": 0}).sort([("last_at", -1), ("last_read_at", -1)]).to_list(20)
        return {**e, "stats": {"readers": total, "downloads": agg[0]["n"] if agg else 0, "recent": recent}}

    @r.get("/admin/ebook/pdf")
    async def admin_ebook_pdf(admin: dict = Depends(require_admin)):
        return FileResponse(pdf_path(await current()), media_type="application/pdf", headers={"Cache-Control": "no-store", "Content-Disposition": "inline; filename=ebook-preview.pdf"})

    @r.put("/admin/ebook")
    async def admin_update(body: EbookIn, request: Request, admin: dict = Depends(require_admin)):
        new = body.model_dump()
        new["title"], new["subtitle"], new["founder_message"] = new["title"].strip(), new["subtitle"].strip(), new["founder_message"].strip()
        new["chapters"] = [{"title": c["title"].strip(), "body": c["body"].strip()} for c in new["chapters"]]
        now = datetime.now(timezone.utc).isoformat()
        await db.settings.update_one({"key": "ebook"}, {"$set": {**new, "updated_at": now, "updated_by": admin.get("name", "")}}, upsert=True)
        pdf_path({**DEFAULT_EBOOK, **new})  # pre-build so the first customer download is instant
        await log_activity(admin, "ebook_updated", request, entity_type="ebook", entity_id="ebook", entity_label=new["title"], status="updated",
                           detail=f"{len(new['chapters'])} chapters · {'visible' if new['visible'] else 'hidden'}")
        return {"ok": True, **(await admin_ebook(Response(), admin))}

    @r.post("/admin/ebook/reset")
    async def admin_reset(request: Request, admin: dict = Depends(require_admin)):
        await db.settings.update_one({"key": "ebook"}, {"$set": {**DEFAULT_EBOOK, "updated_at": datetime.now(timezone.utc).isoformat(), "updated_by": admin.get("name", "")}}, upsert=True)
        pdf_path(DEFAULT_EBOOK)
        await log_activity(admin, "ebook_reset", request, entity_type="ebook", entity_id="ebook", entity_label=DEFAULT_EBOOK["title"], status="reset", detail="Restored default content")
        return {"ok": True, **(await admin_ebook(Response(), admin))}

    return r

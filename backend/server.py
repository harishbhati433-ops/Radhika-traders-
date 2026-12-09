import os
import asyncio
import hmac
import httpx
import io
import re
import uuid
import json
import hashlib
import secrets
from pymongo.errors import DuplicateKeyError
import logging
from pathlib import Path
from datetime import datetime, timezone, timedelta, date
from typing import List, Optional

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

from fastapi import FastAPI, APIRouter, HTTPException, Request, Depends, UploadFile, File, Form, Query, Header, BackgroundTasks
from fastapi.responses import Response, StreamingResponse, RedirectResponse
from starlette.middleware.cors import CORSMiddleware
from starlette.middleware.gzip import GZipMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, Field, EmailStr
from bson import ObjectId

from auth_utils import (
    hash_password, verify_password, create_access_token, generate_otp, needs_rehash,
    generate_referral_code, get_current_user_from_db, ACCOUNT_STATUS_MESSAGES,
)
import email_service
import lead_timeline
from email_service import send_otp_email, send_payment_email, send_campaign_live_email, send_campaign_status_email, campaign_live_html, campaign_status_html, send_broadcast_email, send_welcome_email, welcome_letter_paragraphs, send_report_email, send_admin_withdrawal_alert, send_email, _wrap
from storage_service import init_storage, put_object, get_object, cache_object, delete_object, APP_NAME
from share_kit import qr_png, poster_png
from xlsx_util import xlsx_bytes
from rbac import make_require_perm, make_log_activity, has_perm
from employee_routes import build_router as build_employee_router
from search_routes import build_search_router
from festivals import build_festival_router
from employee_kyc_routes import build_router as build_employee_kyc_router
from attendance_routes import build_router as build_attendance_router
from leave_routes import build_router as build_leave_router
import office_timing
import attendance_policy
from contact_routes import build_router as build_contact_router
from team_routes import build_router as build_team_router
from about_routes import build_router as build_about_router
from home_stats_routes import build_router as build_home_stats_router
from ebook_routes import build_router as build_ebook_router
from stories_routes import build_router as build_stories_router
from password_reset import build_router as build_password_reset_router
from login_alerts import record_admin_login, notify_admin_login_locked
import staff_gates
import two_factor
import campaign_schedule
import contact_settings
import push_service
import assistant_routes
import rewards
import visits

mongo_url = os.environ["MONGO_URL"]
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ["DB_NAME"]]
push_service.init(db)
require_perm = make_require_perm(db)
log_activity = make_log_activity(db)

MIN_WITHDRAWAL = float(os.environ.get("MIN_WITHDRAWAL", "100"))

app = FastAPI()
api = APIRouter(prefix="/api")

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

MIME_TYPES = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png",
              "gif": "image/gif", "webp": "image/webp", "heic": "image/heic", "heif": "image/heif"}


# ----------------------------- Helpers -----------------------------
def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    return s or uuid.uuid4().hex[:8]


async def unique_slug(text: str, exclude_id: str = None) -> str:
    base = slugify(text)
    slug = base
    i = 1
    while True:
        q = {"slug": slug, "is_deleted": False}
        if exclude_id:
            q["_id"] = {"$ne": ObjectId(exclude_id)}
        existing = await db.campaigns.find_one(q)
        if not existing:
            return slug
        i += 1
        slug = f"{base}-{i}"


def public_user(u: dict) -> dict:
    return {
        "id": str(u.get("_id", u.get("id"))),
        "name": u.get("name"),
        "email": u.get("email"),
        "mobile": u.get("mobile"),
        "address": u.get("address"),
        "dob": u.get("dob", ""),
        "avatar_url": u.get("avatar_url", ""),
        "role": u.get("role"),
        "email_verified": u.get("email_verified", False),
        "referral_code": u.get("referral_code"),
        "account_status": u.get("account_status", "active"),
        "account_status_reason": u.get("account_status_reason", ""),
        "kyc": u.get("kyc", {"status": "not_submitted"}),
        "bank": u.get("bank", {}),
        "signup_flags": u.get("signup_flags"),
        "email_change_pending": bool(u.get("pending_email_verification")),
        "app_lock": {"configured": bool((u.get("app_lock") or {}).get("pin_hash")), "enabled": (u.get("app_lock") or {}).get("enabled", True)},
        "created_at": u.get("created_at"),
        "username": u.get("username"),
        "employee_code": u.get("employee_code", ""),
        "permissions": u.get("permissions") if u.get("role") == "employee" else None,
    }


async def get_current_user(request: Request) -> dict:
    user = await get_current_user_from_db(request, db)
    if user.get("role") == "customer":
        sd = await shutdown_state()
        if sd["active"]:
            raise HTTPException(status_code=503, detail={"code": "shutdown", **sd})
    return user


async def require_admin(request: Request) -> dict:
    user = await get_current_user_from_db(request, db)
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return user


def campaign_out(c: dict) -> dict:
    c = dict(c)
    c["id"] = str(c.pop("_id"))
    c["has_lead_form"] = any(f.get("enabled") for f in c.get("lead_fields", []))
    return c


# ----------------------------- Models -----------------------------
class RegisterIn(BaseModel):
    name: str
    email: EmailStr
    mobile: str
    password: str
    address: Optional[str] = ""
    referred_by: Optional[str] = ""
    accepted_terms: bool = False
    terms_version: Optional[str] = ""
    device_fp: Optional[str] = ""
    device_id: Optional[str] = ""
    transaction_pin: Optional[str] = ""  # optional at signup; can still be set later in Profile → Security


class SettingsIn(BaseModel):
    referral_bonus: Optional[float] = None
    min_withdrawal: Optional[float] = None
    signup_bonus: Optional[float] = None
    signup_bonus_enabled: Optional[bool] = None
    withdrawals_enabled: Optional[bool] = None
    withdrawals_paused_message: Optional[str] = None
    referral_daily_limit: Optional[int] = None
    referral_monthly_limit: Optional[int] = None
    withdrawal_days: Optional[List[int]] = None
    withdrawal_dates: Optional[List[int]] = None
    refer_poster_url: Optional[str] = None
    campaign_types: Optional[List[str]] = None
    bill_pay_visible: Optional[bool] = None
    shopping_visible: Optional[bool] = None

IST = timezone(timedelta(hours=5, minutes=30))


def _ist_window_starts() -> tuple:
    now = datetime.now(IST)
    day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    month = day.replace(day=1)
    return day.astimezone(timezone.utc).isoformat(), month.astimezone(timezone.utc).isoformat()


async def referral_usage(code: str) -> dict:
    day_start, month_start = _ist_window_starts()
    q = {"referred_by_code": code, "email_verified": True}
    today = await db.users.count_documents({**q, "created_at": {"$gte": day_start}})
    month = await db.users.count_documents({**q, "created_at": {"$gte": month_start}})
    return {"today": today, "month": month}


DEFAULT_CAMPAIGN_TYPES = ["First Trade", "Trade", "F&O Trade", "Non-Trade", "Turnover", "SIP", "Lump Sum", "Account Opening", "Fund Add", "KYC Complete", "Card Activation", "Loan Disbursal", "Policy Issued", "App Install", "Lead / Form Fill"]


async def get_settings() -> dict:
    s = await db.settings.find_one({"key": "app"}) or {}
    return {"referral_bonus": float(s.get("referral_bonus", 0)), "min_withdrawal": float(s.get("min_withdrawal", MIN_WITHDRAWAL)),
            "signup_bonus": float(s.get("signup_bonus", 50)), "signup_bonus_enabled": bool(s.get("signup_bonus_enabled", True)), "withdrawals_enabled": bool(s.get("withdrawals_enabled", True)),
            "withdrawals_paused_message": s.get("withdrawals_paused_message") or "Withdrawals are temporarily paused by Radhika Traders. Please check back soon.",
            "referral_daily_limit": int(s.get("referral_daily_limit", 2)), "referral_monthly_limit": int(s.get("referral_monthly_limit", 10)),
            "withdrawal_days": [int(d) for d in s.get("withdrawal_days", [])], "withdrawal_dates": [int(d) for d in s.get("withdrawal_dates", [])],
            "refer_poster_url": s.get("refer_poster_url") or "",
            "campaign_types": s.get("campaign_types") or DEFAULT_CAMPAIGN_TYPES,
            "bill_pay_visible": bool(s.get("bill_pay_visible", True)), "shopping_visible": bool(s.get("shopping_visible", True)),
            **{k: s[k] for k in ("extra_bonus_enabled", "extra_bonus_mode", "extra_bonus_amount", "extra_bonus_percent", "scratch_enabled", "scratch_mode", "scratch_percent", "scratch_amount", "scratch_min", "scratch_max") if k in s}}


DAY_NAMES = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
DEFAULT_SHUTDOWN_MSG = "Radhika Traders website is temporarily closed for maintenance. Your account, wallet and leads are completely safe."


async def shutdown_state() -> dict:
    s = await db.settings.find_one({"key": "app"}, {"shutdown_enabled": 1, "shutdown_message": 1, "shutdown_reopen_at": 1, "shutdown_at": 1}) or {}
    enabled = bool(s.get("shutdown_enabled"))
    reopen = s.get("shutdown_reopen_at") or ""
    if enabled and reopen and reopen <= now_iso():
        await db.settings.update_one({"key": "app"}, {"$set": {"shutdown_enabled": False, "shutdown_auto_reopened_at": now_iso()}})
        enabled = False
    return {"active": enabled, "message": s.get("shutdown_message") or DEFAULT_SHUTDOWN_MSG, "reopen_at": reopen if enabled else "",
            "since": s.get("shutdown_at", "") if enabled else ""}


class ShutdownIn(BaseModel):
    enabled: bool
    message: Optional[str] = None
    reopen_at: Optional[str] = None
    password: str


@api.get("/status/public")
async def public_status():
    return await shutdown_state()


@api.get("/admin/shutdown")
async def admin_get_shutdown(admin: dict = Depends(require_admin)):
    s = await db.settings.find_one({"key": "app"}) or {}
    return {**(await shutdown_state()), "enabled_flag": bool(s.get("shutdown_enabled")), "by": s.get("shutdown_by", ""),
            "message": s.get("shutdown_message") or DEFAULT_SHUTDOWN_MSG, "reopen_at": s.get("shutdown_reopen_at", "") or ""}


@api.put("/admin/shutdown")
async def admin_set_shutdown(body: ShutdownIn, request: Request, admin: dict = Depends(require_admin)):
    full = await db.users.find_one({"_id": ObjectId(admin["id"])})
    if not await asyncio.to_thread(verify_password, body.password, full.get("password_hash", "")):
        await _log_security(admin["id"], "shutdown_password_failed", request)
        raise HTTPException(status_code=403, detail="Incorrect admin password. Shutdown state not changed.")
    reopen = (body.reopen_at or "").strip()
    if reopen:
        try:
            dt = datetime.fromisoformat(reopen.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            reopen = dt.astimezone(timezone.utc).isoformat()
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid reopen date/time")
        if body.enabled and reopen <= now_iso():
            raise HTTPException(status_code=400, detail="Reopen time must be in the future")
    upd = {"shutdown_enabled": body.enabled, "shutdown_message": (body.message or "").strip()[:400] or DEFAULT_SHUTDOWN_MSG,
           "shutdown_reopen_at": reopen if body.enabled else "", "shutdown_by": admin["email"], "shutdown_at": now_iso() if body.enabled else "",
           "updated_at": now_iso()}
    await db.settings.update_one({"key": "app"}, {"$set": upd}, upsert=True)
    await _log_security(admin["id"], "shutdown_on" if body.enabled else "shutdown_off", request, f"reopen_at={reopen or '-'}")
    return {"message": "Website is now CLOSED for customers" if body.enabled else "Website is OPEN again for customers", "state": await shutdown_state()}


def withdrawals_open(s: dict) -> tuple:
    if not s["withdrawals_enabled"]:
        return False, s["withdrawals_paused_message"]
    now = datetime.now(IST)
    wd = (now.weekday() + 1) % 7  # 0=Sunday
    if s["withdrawal_days"] and wd not in s["withdrawal_days"]:
        return False, f"Withdrawals are open only on {', '.join(DAY_NAMES[d] for d in sorted(s['withdrawal_days']))}. Today is {DAY_NAMES[wd]}."
    if s["withdrawal_dates"] and now.day not in s["withdrawal_dates"]:
        return False, f"Withdrawals are open only on these dates of the month: {', '.join(str(d) for d in sorted(s['withdrawal_dates']))}. Today is {now.day}."
    return True, ""


class OtpVerifyIn(BaseModel):
    email: EmailStr
    code: str


class ResendOtpIn(BaseModel):
    email: EmailStr
    purpose: str = "signup"


class LoginIn(BaseModel):
    email: EmailStr
    password: str
    portal: str = "customer"


class LoginEmailOtpIn(LoginIn):
    code: str


class Login2faIn(LoginIn):
    code: str
    remember_device: bool = False


TRUSTED_DEVICE_DAYS = 30
TWO_FA_MAX_TRIES = 5
BOT_UA = re.compile(r"bot|crawl|spider|slurp|headlesschrome|lighthouse|googlebot|google-inspectiontool|adsbot|mediapartners|apis-google|feedfetcher|storebot|bingpreview|yandex|duckduck|baidu|facebookexternalhit|whatsapp|telegram|twitter|linkedin|discord|curl|wget|python-requests|go-http-client")


def _tdev_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


async def _trusted_device_ok(user: dict, request: Request) -> bool:
    return await two_factor.trusted_ok(db, user, request)


async def _send_2fa_otp(user: dict) -> bool:
    email = user["email"]
    recent = await db.otp_codes.find_one({"email": email, "purpose": "admin_2fa", "used": False, "created_at": {"$gt": (datetime.now(timezone.utc) - timedelta(seconds=45)).isoformat()}})
    if recent:
        return True
    code = generate_otp()
    await db.otp_codes.delete_many({"email": email, "purpose": "admin_2fa"})
    await db.otp_codes.insert_one({"email": email, "code_hash": _tdev_hash(code), "purpose": "admin_2fa", "tries": 0,
                                   "expires_at": (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat(), "used": False, "created_at": now_iso()})
    sent = await send_otp_email(email, user.get("name", ""), code, "admin_2fa")
    logger.info(f"[OTP admin_2fa] {email} (sent={bool(sent)})")
    return bool(sent)


class AdminEmailChangeIn(BaseModel):
    new_email: EmailStr
    reason: str = ""


class ForgotIn(BaseModel):
    email: EmailStr


class ResetIn(BaseModel):
    email: EmailStr
    code: str
    new_password: str


class ProfileIn(BaseModel):
    name: Optional[str] = None
    mobile: Optional[str] = None
    address: Optional[str] = None
    dob: Optional[str] = None
    avatar_url: Optional[str] = None


class KycIn(BaseModel):
    pan: str
    aadhaar: Optional[str] = ""
    bank_account: str
    ifsc: str
    account_holder: str
    upi: Optional[str] = ""
    upi_qr_url: Optional[str] = ""
    bank_account_confirm: Optional[str] = None
class CategoryIn(BaseModel):
    name: str
    enabled: bool = True


class CategoryUpdate(BaseModel):
    name: Optional[str] = None
    enabled: Optional[bool] = None


class AffiliateLink(BaseModel):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex)
    label: str = "Primary Link"
    url: str
    is_primary: bool = False
    is_active: bool = True


class CampaignIn(BaseModel):
    offer_name: str
    company: str = ""
    category: str = ""
    payout_amount: float = 0
    payout_type: str = "Fixed"
    benefits: str = ""
    customer_benefit: str = ""
    affiliate_payout: str = ""
    investment: str = ""
    campaign_type: str = "First Trade"
    description: str = ""
    requirements: str = ""
    important_notes: str = ""
    min_requirement: str = ""
    max_payout: str = ""
    special_bonus: str = ""
    payment_timeline: str = ""
    validity: str = ""
    important_conditions: str = ""
    start_date: str = ""
    end_date: str = ""
    budget: str = ""
    report_frequency: str = ""
    payment_terms: str = ""
    logo_url: str = ""
    banner_url: str = ""
    status: str = "live"
    offer_enabled: bool = True
    show_in_slider: bool = True
    slider_order: int = 0
    banner_headline: str = ""
    banner_tagline: str = ""
    affiliate_links: List[AffiliateLink] = []
    lead_fields: List[dict] = []
    token_passing: bool = False
    token_param: str = "user_id"
    poster_url: str = ""


TOKEN_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def new_lead_token() -> str:
    return "RT-" + "".join(secrets.choice(TOKEN_ALPHABET) for _ in range(8))


PLACEHOLDER_RX = re.compile(r"\{\{?\s*(user_?unique_?id|user_?id|token)\s*\}?\}", re.I)


def _redirect_with_token(c: dict, slug: str, token: str) -> str:
    url = _primary_link(c) or f"/campaign/{slug}"
    if not c.get("token_passing") or not token:
        return PLACEHOLDER_RX.sub("", url)
    if PLACEHOLDER_RX.search(url):
        return PLACEHOLDER_RX.sub(token, url)
    if url.endswith(("_", "-", "=", "/", ":")):
        return url + token
    from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
    param = re.sub(r"[^A-Za-z0-9_\-\.]", "", c.get("token_param") or "") or "user_id"
    parts = urlsplit(url)
    q = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if k != param] + [(param, token)]
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(q), parts.fragment))


class SliderSettingsIn(BaseModel):
    show_in_slider: Optional[bool] = None
    slider_order: Optional[int] = None
    banner_headline: Optional[str] = None
    banner_tagline: Optional[str] = None


LEAD_FIELDS = [
    ("name", "Full Name"), ("mobile", "Mobile Number"), ("email", "Gmail / Email ID"), ("pan", "PAN Number"),
    ("dob", "Date of Birth"), ("aadhaar", "Aadhaar Number"), ("bank_account", "Bank Account Number"),
    ("ifsc", "IFSC Code"), ("upi", "UPI ID"), ("address", "Address"),
]


def normalize_lead_fields(fields: list) -> list:
    given = {f.get("key"): f for f in (fields or []) if isinstance(f, dict)}
    return [{"key": k, "label": given.get(k, {}).get("label") or label,
             "enabled": bool(given.get(k, {}).get("enabled", False)),
             "required": bool(given.get(k, {}).get("required", False)) and bool(given.get(k, {}).get("enabled", False))}
            for k, label in LEAD_FIELDS]


class LeadIn(BaseModel):
    ref: Optional[str] = ""
    data: dict = {}


class LeadStatusIn(BaseModel):
    status: Optional[str] = None            # pending | approved | rejected
    account_status: Optional[str] = None    # pending | account_opened | rejected
    reject_reason: Optional[str] = ""


class CreditIn(BaseModel):
    user_id: str
    amount: float
    description: str = "Earning credit"
    campaign_id: Optional[str] = None
    ref_id: Optional[str] = None


class LeadFundIn(BaseModel):
    amount: float
    note: str = ""


class WalletAdjustIn(BaseModel):
    user_id: str
    mode: str  # add | deduct | zero
    amount: float = 0
    reason: str


class WithdrawIn(BaseModel):
    amount: float
    method: str
    details: str = ""
    transaction_password: str = ""


class WithdrawStatusIn(BaseModel):
    status: str
    admin_note: Optional[str] = ""
    proof_url: Optional[str] = ""
    utr: Optional[str] = ""


class BannerIn(BaseModel):
    title: str = ""
    subtitle: str = ""
    image_url: str
    link: str = ""
    campaign_id: str = ""
    enabled: bool = True
    order: int = 0


# ----------------------------- Auth -----------------------------
def _norm_mobile(m: str) -> str:
    d = re.sub(r"\D", "", m or "")
    return d[-10:] if len(d) >= 10 else d


@api.post("/auth/register")
async def register(body: RegisterIn, request: Request):
    if (await shutdown_state())["active"]:
        raise HTTPException(status_code=503, detail={"code": "shutdown", **(await shutdown_state())})
    email = body.email.lower()
    mobile = _norm_mobile(body.mobile)
    if not body.accepted_terms:
        raise HTTPException(status_code=400, detail="Please accept the Partner Declaration & Terms to create your account.")
    if len(mobile) != 10:
        raise HTTPException(status_code=400, detail="Please enter a valid 10-digit mobile number.")
    existing = await db.users.find_one({"email": email})
    if existing and (existing.get("email_verified") or existing.get("account_status") == "deleted"):
        raise HTTPException(status_code=400, detail="This email is already registered. Please login or use Forgot Password.")
    mob_owner = await db.users.find_one({"mobile": {"$regex": f"{mobile}$"}, "email": {"$ne": email}, "$or": [{"email_verified": True}, {"account_status": "deleted"}]})
    if mob_owner:
        raise HTTPException(status_code=400, detail="This mobile number is already registered with another account. Please login with that account.")
    ref_code = (body.referred_by or "").strip().upper()
    if ref_code and not await db.users.find_one({"referral_code": ref_code, "role": "customer"}):
        ref_code = ""  # unknown code: still let the account be created, just without a referrer
    txn_pin = (body.transaction_pin or "").strip()
    if txn_pin:
        if not re.fullmatch(r"\d{4,6}", txn_pin):
            raise HTTPException(status_code=400, detail="Transaction PIN must be a 4–6 digit number")
        if txn_pin == body.password:
            raise HTTPException(status_code=400, detail="Transaction PIN must be different from your login password")
    doc = {
        "name": body.name,
        "email": email,
        "mobile": mobile,
        "address": body.address or "",
        "password_hash": hash_password(body.password),
        "role": "customer",
        "email_verified": False,
        "terms_accepted": {"version": (body.terms_version or "")[:20], "accepted_at": datetime.now(timezone.utc).isoformat()},
        "referral_code": generate_referral_code(),
        "kyc": {"status": "not_submitted"},
        "bank": {},
        "referred_by_code": ref_code,
        "referral_bonus_paid": False,
        "signup_device": {"fp": (body.device_fp or "")[:64], "id": (body.device_id or "")[:64], "ip": _client_ip(request), "ua": (request.headers.get("user-agent") or "")[:200], "at": now_iso()},
        "created_at": now_iso(),
    }
    if txn_pin:
        doc["txn_password_hash"] = hash_password(txn_pin)
        doc["txn_failed"] = 0
        doc["txn_set_at_signup"] = True
    if existing:
        await db.users.update_one({"email": email}, {"$set": doc, **({} if txn_pin else {"$unset": {"txn_password_hash": "", "txn_failed": "", "txn_set_at_signup": ""}})})
    else:
        await db.users.insert_one(doc)
    code = generate_otp()
    await db.otp_codes.delete_many({"email": email, "purpose": "signup"})
    await db.otp_codes.insert_one({
        "email": email, "code": code, "purpose": "signup",
        "expires_at": (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat(),
        "used": False, "created_at": now_iso(),
    })
    sent = await send_otp_email(email, body.name, code, "signup")
    logger.info(f"[OTP signup] {email} -> {code} (sent={bool(sent)})")
    if not sent:
        if not existing:
            await db.users.delete_one({"email": email, "email_verified": False})
        await db.otp_codes.delete_many({"email": email, "purpose": "signup"})
        raise email_service.otp_unavailable()
    return {"message": "OTP sent to your email", "email": email}


@api.post("/auth/verify-otp")
async def verify_otp(body: OtpVerifyIn, request: Request, background: BackgroundTasks):
    email = body.email.lower()
    rec = await db.otp_codes.find_one({"email": email, "purpose": "signup", "used": False})
    if not rec or rec["code"] != body.code:
        raise HTTPException(status_code=400, detail="Invalid OTP code")
    if datetime.fromisoformat(rec["expires_at"]) < datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="OTP expired. Please request a new one.")
    await db.otp_codes.update_one({"_id": rec["_id"]}, {"$set": {"used": True}})
    await apply_device_rule(email)
    await apply_referral_limit(email)
    await db.users.update_one({"email": email}, {"$set": {"email_verified": True}})
    user = await db.users.find_one({"email": email})
    await pay_referral_bonus(user)
    await pay_dedicated_referral(user)
    if user["role"] == "customer":
        s = await get_settings()
        bonus = s["signup_bonus"] if s["signup_bonus_enabled"] else 0
        await db.users.update_one({"_id": user["_id"]}, {"$set": {"welcome": {"issued_at": now_iso(), "signup_bonus": bonus}}})
        await lock_signup_bonus(user)
        origin = request.headers.get("origin") or str(request.base_url).rstrip("/")
        background.add_task(send_welcome_email, email, user.get("name", ""), user.get("referral_code", ""), bonus, f"{origin}/app/dashboard")
    token = create_access_token(str(user["_id"]), email, user["role"], user.get("token_version", 0))
    return {"token": token, "user": public_user(user)}


@api.get("/me/welcome-letter")
async def my_welcome_letter(user: dict = Depends(get_current_user)):
    u = await db.users.find_one({"_id": ObjectId(user["id"])})
    w = u.get("welcome") or {}
    issued = w.get("issued_at") or u.get("created_at") or now_iso()
    bonus = float(w.get("signup_bonus", 0) or 0)
    return {"name": u.get("name", ""), "referral_code": u.get("referral_code", ""), "issued_at": issued, "signup_bonus": bonus,
            "paragraphs": welcome_letter_paragraphs(u.get("name", ""), u.get("referral_code", ""), bonus)}


@api.post("/me/welcome-letter/resend")
async def resend_welcome_letter(request: Request, background: BackgroundTasks, user: dict = Depends(get_current_user)):
    u = await db.users.find_one({"_id": ObjectId(user["id"])})
    bonus = float((u.get("welcome") or {}).get("signup_bonus", 0) or 0)
    origin = request.headers.get("origin") or str(request.base_url).rstrip("/")
    background.add_task(send_welcome_email, u["email"], u.get("name", ""), u.get("referral_code", ""), bonus, f"{origin}/app/dashboard")
    return {"message": "Welcome letter sent to your email"}


async def _device_dup(u: dict):
    """Earlier verified customer that signed up from the same device (fingerprint or stored device id)."""
    d = u.get("signup_device") or {}
    ors = [{"signup_device.fp": d["fp"]}] if d.get("fp") else []
    if d.get("id"):
        ors.append({"signup_device.id": d["id"]})
    if not ors:
        return None
    return await db.users.find_one({"_id": {"$ne": u["_id"]}, "role": "customer", "email_verified": True, "account_status": {"$ne": "deleted"}, "$or": ors},
                                   {"name": 1, "email": 1, "referral_code": 1})


async def apply_device_rule(email: str) -> None:
    """One device = one rewarded account. A second signup from the same device still gets an account, but no referral / dedicated / signup bonus."""
    u = await db.users.find_one({"email": email})
    if not u or u.get("role") != "customer":
        return
    flags = {}
    dup = await _device_dup(u)
    if dup:
        flags["same_device"] = True
        flags["dup_of"] = dup.get("referral_code") or dup.get("email")
        flags["dup_user_id"] = str(dup["_id"])
    ip = (u.get("signup_device") or {}).get("ip")
    if ip:
        since = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
        same_ip = await db.users.find({"_id": {"$ne": u["_id"]}, "role": "customer", "signup_device.ip": ip, "created_at": {"$gte": since}}, {"referral_code": 1}).to_list(20)
        if same_ip:
            flags["same_ip_with"] = [s.get("referral_code") for s in same_ip if s.get("referral_code")]
    if not flags:
        return
    upd = {"signup_flags": {**flags, "flagged_at": now_iso()}}
    if dup:
        referrer = await db.users.find_one({"referral_code": u.get("referred_by_code") or "", "role": "customer"}, {"_id": 1}) if u.get("referred_by_code") else None
        upd.update({"referral_bonus_paid": True, "dedicated_referral_paid": True, "referral_limit_exceeded": "device", "referred_by_user_id": str(referrer["_id"]) if referrer else ""})
        logger.info(f"[device rule] {email} signed up from the same device as {flags['dup_of']} — no referral/signup bonus")
    await db.users.update_one({"_id": u["_id"]}, {"$set": upd})


async def apply_referral_limit(email: str) -> None:
    """If the referrer's daily/monthly limit is already full, the signup still succeeds but no referral payout is made."""
    u = await db.users.find_one({"email": email}, {"referred_by_code": 1, "referral_bonus_paid": 1})
    code = (u or {}).get("referred_by_code")
    if not code or u.get("referral_bonus_paid"):
        return
    s, usage = await asyncio.gather(get_settings(), referral_usage(code))
    daily, monthly = s["referral_daily_limit"], s["referral_monthly_limit"]
    reason = "daily" if daily and usage["today"] >= daily else "monthly" if monthly and usage["month"] >= monthly else ""
    if not reason:
        return
    referrer = await db.users.find_one({"referral_code": code, "role": "customer"}, {"_id": 1})
    await db.users.update_one({"_id": u["_id"]}, {"$set": {"referral_bonus_paid": True, "dedicated_referral_paid": True, "referral_limit_exceeded": reason,
                                                            "referred_by_user_id": str(referrer["_id"]) if referrer else ""}})
    logger.info(f"[referral limit] {email} joined via {code} but {reason} limit reached — no payout")


async def pay_referral_bonus(new_user: dict):
    code = new_user.get("referred_by_code")
    if not code or new_user.get("referral_bonus_paid"):
        return
    referrer = await db.users.find_one({"referral_code": code, "role": "customer"})
    if not referrer or str(referrer["_id"]) == str(new_user["_id"]):
        return
    settings = await get_settings()
    amount = settings["referral_bonus"]
    await db.users.update_one({"_id": new_user["_id"]}, {"$set": {"referral_bonus_paid": True, "referred_by_user_id": str(referrer["_id"])}})
    if amount <= 0:
        return
    ded = await db.dedicated_referrals.find_one({"user_id": str(referrer["_id"]), "enabled": True}, {"payout": 1})
    if ded and float(ded.get("payout", 0)) > 0:
        return  # dedicated referral payout replaces the standard referral bonus — never pay both
    await db.transactions.insert_one({
        "user_id": str(referrer["_id"]), "amount": amount, "type": "credit",
        "description": f"Referral bonus - {new_user.get('name', 'new partner')} joined", "ref_id": f"REF-{uuid.uuid4().hex[:8].upper()}",
        "campaign_id": None, "status": "completed", "created_at": now_iso(),
    })


@api.get("/settings/public")
async def public_settings():
    s = await get_settings()
    is_open, reason = withdrawals_open(s)
    raw = await db.settings.find_one({"key": "app"}) or {}
    bonus = s["signup_bonus"] if s["signup_bonus_enabled"] else 0
    return {**s, "signup_bonus": bonus, "withdrawals_open": is_open, "withdrawals_closed_reason": reason, "refer_poster_url": s.get("refer_poster_url", ""), "reward_rules": rewards.reward_rules(raw, bonus)}


@api.put("/admin/settings")
async def update_settings(body: SettingsIn, admin: dict = Depends(require_admin)):
    upd = {}
    if body.referral_bonus is not None:
        if body.referral_bonus < 0:
            raise HTTPException(status_code=400, detail="Bonus cannot be negative")
        upd["referral_bonus"] = body.referral_bonus
    if body.min_withdrawal is not None:
        if body.min_withdrawal < 1:
            raise HTTPException(status_code=400, detail="Minimum withdrawal must be at least Rs.1")
        upd["min_withdrawal"] = body.min_withdrawal
    if body.signup_bonus is not None:
        if body.signup_bonus < 0:
            raise HTTPException(status_code=400, detail="Signup bonus cannot be negative")
        upd["signup_bonus"] = body.signup_bonus
    if body.signup_bonus_enabled is not None:
        upd["signup_bonus_enabled"] = body.signup_bonus_enabled
    if body.withdrawals_enabled is not None:
        upd["withdrawals_enabled"] = body.withdrawals_enabled
    if body.withdrawals_paused_message is not None:
        upd["withdrawals_paused_message"] = body.withdrawals_paused_message.strip()[:300]
    for k in ("referral_daily_limit", "referral_monthly_limit"):
        v = getattr(body, k)
        if v is not None:
            if v < 0:
                raise HTTPException(status_code=400, detail="Limit cannot be negative (0 = unlimited)")
            upd[k] = int(v)
    if body.withdrawal_days is not None:
        upd["withdrawal_days"] = sorted({int(d) for d in body.withdrawal_days if 0 <= int(d) <= 6})
    if body.withdrawal_dates is not None:
        upd["withdrawal_dates"] = sorted({int(d) for d in body.withdrawal_dates if 1 <= int(d) <= 31})
    if body.refer_poster_url is not None:
        upd["refer_poster_url"] = body.refer_poster_url.strip()[:500]
    if body.campaign_types is not None:
        seen, types = set(), []
        for t in body.campaign_types:
            t = " ".join(str(t).split())[:40]
            if t and t.lower() not in seen:
                seen.add(t.lower()); types.append(t)
        if not types:
            raise HTTPException(status_code=400, detail="At least one campaign type is required")
        upd["campaign_types"] = types[:60]
    for k in ("bill_pay_visible", "shopping_visible"):
        v = getattr(body, k)
        if v is not None:
            upd[k] = bool(v)
    if not upd:
        raise HTTPException(status_code=400, detail="Nothing to update")
    await db.settings.update_one({"key": "app"}, {"$set": {**upd, "updated_at": now_iso()}}, upsert=True)
    s = await get_settings()
    is_open, reason = withdrawals_open(s)
    return {**s, "withdrawals_open": is_open, "withdrawals_closed_reason": reason}


@api.get("/my-referrals")
async def my_referrals(user: dict = Depends(get_current_user)):
    joined = await db.users.find({"referred_by_user_id": user["id"]}, {"name": 1, "created_at": 1, "email_verified": 1, "kyc.status": 1, "referral_limit_exceeded": 1}).sort("created_at", -1).to_list(500)
    earned = await db.transactions.aggregate([
        {"$match": {"user_id": user["id"], "type": "credit", "ref_id": {"$regex": "^REF-"}}},
        {"$group": {"_id": None, "s": {"$sum": "$amount"}}}]).to_list(1)
    usage = await referral_usage(user.get("referral_code", ""))
    s = await get_settings()
    ded = await db.dedicated_referrals.find_one({"user_id": user["id"]})
    ded_out = None
    if ded and ded.get("enabled"):
        ded_out = {"enabled": True, "payout": ded.get("payout", 0), "eligible_count": ded.get("eligible_count", 0),
                   "total_earned": round(ded.get("total_earned", 0), 2), "since": ded.get("created_at")}
    return {"count": len(joined), "earned": round(earned[0]["s"], 2) if earned else 0, "dedicated": ded_out,
            "today": usage["today"], "month": usage["month"], "daily_limit": s["referral_daily_limit"], "monthly_limit": s["referral_monthly_limit"],
            "recent": [{"name": j.get("name"), "joined_at": j.get("created_at"), "kyc": j.get("kyc", {}).get("status", "not_submitted"),
                        "limit_exceeded": j.get("referral_limit_exceeded") or ""} for j in joined[:50]]}


@api.post("/auth/resend-otp")
async def resend_otp(body: ResendOtpIn):
    email = body.email.lower()
    user = await db.users.find_one({"email": email})
    if not user:
        raise HTTPException(status_code=404, detail="Email not found")
    code = generate_otp()
    await db.otp_codes.delete_many({"email": email, "purpose": body.purpose})
    await db.otp_codes.insert_one({
        "email": email, "code": code, "purpose": body.purpose,
        "expires_at": (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat(),
        "used": False, "created_at": now_iso(),
    })
    sent = await send_otp_email(email, user.get("name", ""), code, body.purpose)
    logger.info(f"[OTP {body.purpose}] {email} -> {code} (sent={bool(sent)})")
    if not sent:
        raise email_service.otp_unavailable()
    return {"message": "OTP resent"}


LOGIN_MAX_ATTEMPTS = 5
LOGIN_LOCK_MINUTES = 15


def _client_ip(request: Request) -> str:
    return request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()


@api.post("/auth/login")
async def login(body: LoginIn, request: Request, background: BackgroundTasks):
    email = body.email.lower()
    ip = _client_ip(request)
    identifier = f"admin:{email}" if body.portal == "admin" else f"{ip}:{email}"
    now = now_iso()
    rec, user = await asyncio.gather(db.login_attempts.find_one({"identifier": identifier}), db.users.find_one({"email": email}))
    if rec and rec.get("count", 0) >= LOGIN_MAX_ATTEMPTS and (rec.get("locked_until") or "") > now:
        mins = max(1, int((datetime.fromisoformat(rec["locked_until"]) - datetime.now(timezone.utc)).total_seconds() // 60) + 1)
        raise HTTPException(status_code=429, detail=f"Too many failed login attempts. Account locked. Try again after {mins} minutes.")
    if rec and (rec.get("locked_until") or "") and rec["locked_until"] <= now:
        await db.login_attempts.delete_one({"_id": rec["_id"]})
        rec = None
    ok = bool(user) and await asyncio.to_thread(verify_password, body.password, user.get("password_hash", ""))
    if ok and user.get("role") == "customer":
        sd = await shutdown_state()
        if sd["active"]:
            raise HTTPException(status_code=503, detail={"code": "shutdown", **sd})
    if not ok:
        count = (rec.get("count", 0) if rec else 0) + 1
        upd = {"$set": {"identifier": identifier, "email": email, "count": count, "updated_at": now}}
        if count >= LOGIN_MAX_ATTEMPTS:
            upd["$set"]["locked_until"] = (datetime.now(timezone.utc) + timedelta(minutes=LOGIN_LOCK_MINUTES)).isoformat()
            if user:
                await _log_security(str(user["_id"]), "login_locked", request, f"{count} failed attempts · IP {ip}")
                if user.get("role") == "admin":
                    asyncio.create_task(notify_admin_login_locked(db, user, request, ip, LOGIN_LOCK_MINUTES, count,
                                                                  request.headers.get("origin") or _origin(request)))
        await db.login_attempts.update_one({"identifier": identifier}, upd, upsert=True)
        left = LOGIN_MAX_ATTEMPTS - count
        if count >= LOGIN_MAX_ATTEMPTS:
            raise HTTPException(status_code=429, detail=f"Too many failed login attempts. Account locked for {LOGIN_LOCK_MINUTES} minutes.")
        raise HTTPException(status_code=401, detail=f"Invalid email or password. {left} attempt{'s' if left != 1 else ''} left before lock.")
    if rec:
        await db.login_attempts.delete_one({"identifier": identifier})
    st = user.get("account_status", "active")
    if st == "deleted":
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    if st in ACCOUNT_STATUS_MESSAGES:
        raise HTTPException(status_code=403, detail=ACCOUNT_STATUS_MESSAGES[st])
    if user["role"] == "employee":
        raise HTTPException(status_code=403, detail="Employees must log in from the Employee Login page.")
    if body.portal == "admin" and user["role"] != "admin":
        raise HTTPException(status_code=403, detail="This login is for admin only. Please use the customer login.")
    if body.portal != "admin" and user["role"] == "admin":
        raise HTTPException(status_code=403, detail="Admin accounts cannot log in here. Please use the Admin Login page.")
    if user["role"] == "customer" and not user.get("email_verified"):
        raise HTTPException(status_code=403, detail="Please verify your email first")
    if user["role"] == "customer" and user.get("pending_email_verification"):
        await _send_email_change_otp(user)
        return {"otp_required": True, "email": email, "message": "Your login email was updated by Radhika Traders. Enter the OTP sent to this new email to continue."}
    if user["role"] == "admin" and user.get("two_factor_enabled", True) and not await _trusted_device_ok(user, request):
        if not await _send_2fa_otp(user):
            raise email_service.otp_unavailable()
        await _log_security(str(user["_id"]), "2fa_challenge", request, f"OTP sent · IP {ip}")
        return {"two_factor_required": True, "email": email, "message": "Verification code sent to your email."}
    return await _finish_login(user, body, request, background)


async def _verify_admin_password(body: LoginIn) -> dict:
    user = await db.users.find_one({"email": body.email.lower(), "role": "admin"})
    if not user or not await asyncio.to_thread(verify_password, body.password, user.get("password_hash", "")):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    return user


@api.post("/auth/login/resend-2fa")
async def login_resend_2fa(body: LoginIn):
    user = await _verify_admin_password(body)
    if not await _send_2fa_otp(user):
        raise email_service.otp_unavailable()
    return {"message": "Code resent"}


@api.post("/auth/login/verify-2fa")
async def login_verify_2fa(body: Login2faIn, request: Request, background: BackgroundTasks):
    user = await _verify_admin_password(body)
    rec = await db.otp_codes.find_one({"email": user["email"], "purpose": "admin_2fa", "used": False})
    if not rec or rec["expires_at"] < now_iso():
        raise HTTPException(status_code=400, detail="Code expired. Please request a new one.")
    if rec.get("tries", 0) >= TWO_FA_MAX_TRIES:
        await db.otp_codes.delete_one({"_id": rec["_id"]})
        await _log_security(str(user["_id"]), "2fa_failed_locked", request, f"IP {_client_ip(request)}")
        raise HTTPException(status_code=429, detail="Too many wrong codes. Request a new code.")
    if rec["code_hash"] != _tdev_hash(body.code.strip()):
        await db.otp_codes.update_one({"_id": rec["_id"]}, {"$inc": {"tries": 1}})
        left = TWO_FA_MAX_TRIES - rec.get("tries", 0) - 1
        raise HTTPException(status_code=400, detail=f"Wrong code. {left} attempt{'s' if left != 1 else ''} left.")
    await db.otp_codes.update_one({"_id": rec["_id"]}, {"$set": {"used": True}})
    await _log_security(str(user["_id"]), "2fa_verified", request, f"IP {_client_ip(request)}")
    out = await _finish_login(user, body, request, background)
    if body.remember_device:
        out["trusted_device"] = await two_factor.issue_trusted(db, user, request)
    return out


@api.get("/gate/{slug}")
async def resolve_gate(slug: str, request: Request):
    """Public: tells the SPA which staff portal a secret link unlocks. Bots and unknown slugs get a plain 404."""
    ua = request.headers.get("user-agent", "").lower()
    if BOT_UA.search(ua):
        raise HTTPException(status_code=404, detail="Not found")
    portal = staff_gates.portal_for(slug)
    if not portal:
        raise HTTPException(status_code=404, detail="Not found")
    return {"portal": portal}


def _gate_links(request: Request) -> dict:
    origin = request.headers.get("origin") or _origin(request)
    return {"admin": staff_gates.link(origin, "admin"), "employee": staff_gates.link(origin, "employee"), "rotated_at": staff_gates._cache.get("rotated_at")}


@api.get("/admin/security/gates")
async def get_gates(request: Request, admin: dict = Depends(require_admin)):
    return _gate_links(request)


@api.post("/admin/security/gates/rotate")
async def rotate_gates(request: Request, admin: dict = Depends(require_admin)):
    await staff_gates.rotate(db)
    await _log_security(admin["id"], "staff_links_rotated", request, "admin + employee secret links changed")
    return _gate_links(request)


@api.get("/admin/security/trusted-devices")
async def list_trusted_devices(request: Request, admin: dict = Depends(require_admin)):
    cur = request.headers.get("x-trusted-device", "")
    rows = await db.admin_trusted_devices.find({"user_id": admin["id"], "expires_at": {"$gt": now_iso()}}).sort("last_used", -1).to_list(50)
    return [{"id": str(r["_id"]), "browser": r["browser"], "os": r["os"], "ip": r.get("ip", ""), "created_at": r["created_at"], "last_used": r["last_used"], "expires_at": r["expires_at"],
             "current": bool(cur) and r["token_hash"] == _tdev_hash(cur)} for r in rows]


@api.delete("/admin/security/trusted-devices/{tid}")
async def revoke_trusted_device(tid: str, request: Request, admin: dict = Depends(require_admin)):
    if tid == "all":
        res = await db.admin_trusted_devices.delete_many({"user_id": admin["id"]})
        await _log_security(admin["id"], "trusted_devices_revoked", request, f"{res.deleted_count} device(s)")
        return {"ok": True, "removed": res.deleted_count}
    if not ObjectId.is_valid(tid):
        raise HTTPException(status_code=404, detail="Device not found")
    res = await db.admin_trusted_devices.delete_one({"_id": ObjectId(tid), "user_id": admin["id"]})
    if not res.deleted_count:
        raise HTTPException(status_code=404, detail="Device not found")
    await _log_security(admin["id"], "trusted_device_revoked", request, tid)
    return {"ok": True}


async def _finish_login(user: dict, body: LoginIn, request: Request, background: BackgroundTasks):
    email = user["email"]
    token = create_access_token(str(user["_id"]), email, user["role"], user.get("token_version", 0))
    if user["role"] == "admin":
        origin = request.headers.get("origin") or str(request.base_url).rstrip("/")
        background.add_task(record_admin_login, db, user, request, _client_ip(request), origin, _log_security)
    if needs_rehash(user.get("password_hash", "")):
        new_hash = await asyncio.to_thread(hash_password, body.password)
        await db.users.update_one({"_id": user["_id"], "password_hash": user["password_hash"]}, {"$set": {"password_hash": new_hash}})
    return {"token": token, "user": public_user(user)}


async def _send_email_change_otp(user: dict) -> bool:
    """OTP to the admin-set new email; throttled to one per 45s so repeated logins don't spam."""
    email = user["email"]
    recent = await db.otp_codes.find_one({"email": email, "purpose": "email_change", "used": False, "created_at": {"$gt": (datetime.now(timezone.utc) - timedelta(seconds=45)).isoformat()}})
    if recent:
        return True
    code = generate_otp()
    await db.otp_codes.delete_many({"email": email, "purpose": "email_change"})
    await db.otp_codes.insert_one({"email": email, "code": code, "purpose": "email_change", "expires_at": (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat(), "used": False, "created_at": now_iso()})
    sent = await send_otp_email(email, user.get("name", ""), code, "email_change")
    logger.info(f"[OTP email_change] {email} -> {code} (sent={bool(sent)})")
    return bool(sent)


@api.post("/auth/login/resend-email-otp")
async def login_resend_email_otp(body: LoginIn):
    user = await db.users.find_one({"email": body.email.lower()})
    if not user or not await asyncio.to_thread(verify_password, body.password, user.get("password_hash", "")) or not user.get("pending_email_verification"):
        raise HTTPException(status_code=400, detail="Invalid request.")
    if not await _send_email_change_otp(user):
        raise email_service.otp_unavailable()
    return {"message": "OTP sent"}


@api.post("/auth/login/verify-email-otp")
async def login_verify_email_otp(body: LoginEmailOtpIn, request: Request, background: BackgroundTasks):
    email = body.email.lower()
    user = await db.users.find_one({"email": email})
    if not user or not await asyncio.to_thread(verify_password, body.password, user.get("password_hash", "")):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    pend = user.get("pending_email_verification")
    if not pend:
        return await _finish_login(user, body, request, background)
    rec = await db.otp_codes.find_one({"email": email, "purpose": "email_change", "used": False})
    if not rec or rec["code"] != body.code.strip():
        raise HTTPException(status_code=400, detail="Invalid OTP code")
    if datetime.fromisoformat(rec["expires_at"]) < datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="OTP expired. Please request a new one.")
    await db.otp_codes.update_one({"_id": rec["_id"]}, {"$set": {"used": True}})
    hist = {**pend, "verified_at": now_iso(), "new_email": email}
    await db.users.update_one({"_id": user["_id"]}, {"$unset": {"pending_email_verification": ""}, "$set": {"email_verified": True}, "$push": {"email_history": hist}})
    await _log_security(str(user["_id"]), "email_change_verified", request, f"{pend.get('old_email')} → {email}")
    user = await db.users.find_one({"_id": user["_id"]})
    return await _finish_login(user, body, request, background)


@api.put("/admin/customers/{uid}/email")
async def admin_change_customer_email(uid: str, body: AdminEmailChangeIn, request: Request, admin: dict = Depends(require_admin)):
    if not ObjectId.is_valid(uid):
        raise HTTPException(status_code=404, detail="Customer not found")
    u = await db.users.find_one({"_id": ObjectId(uid), "role": "customer"})
    if not u:
        raise HTTPException(status_code=404, detail="Customer not found")
    new_email = body.new_email.lower().strip()
    if new_email == u["email"]:
        raise HTTPException(status_code=400, detail="This is already the customer's email.")
    if await db.users.find_one({"email": new_email}):
        raise HTTPException(status_code=400, detail="This email is already used by another account.")
    old_email = u["email"]
    pend = {"old_email": old_email, "changed_by": admin.get("email") or admin.get("username", ""), "changed_at": now_iso(), "reason": body.reason.strip()[:200]}
    await db.users.update_one({"_id": u["_id"]}, {"$set": {"email": new_email, "pending_email_verification": pend}, "$inc": {"token_version": 1}})
    await db.otp_codes.delete_many({"email": old_email})
    await _log_security(uid, "email_changed_by_admin", request, f"{old_email} → {new_email}")
    await log_activity(admin, "customer_email_changed", request, entity_type="customer", entity_id=u.get("referral_code", uid), entity_label=u.get("name", ""), client_id=uid, client_name=u.get("name", ""), status="updated", detail=f"{old_email} → {new_email}")
    await push_service.notify_one({"user_id": uid, "title": "Login email updated", "body": f"Your login email is now {new_email}. Verify it with the OTP at your next login.",
                                   "link": "/app/profile", "type": "security", "read": False, "created_at": now_iso()})
    if not old_email.endswith("@employee.radhikatraders.net"):
        asyncio.create_task(send_email(to=old_email, subject="Your Radhika Traders login email was changed",
                                       html=_wrap("Login email changed", f"<p>Hi {u.get('name', '')},</p><p>Radhika Traders updated the login email on your partner account to <b>{new_email}</b>. From now on, please log in with the new email. If you did not request this, contact us immediately at radhikatradersofficial@gmail.com.</p>")))
    return {"ok": True, "email": new_email, "message": f"Email updated. {u.get('name', 'Customer')} must verify {new_email} with an OTP at next login."}


@api.get("/auth/me")
async def me(user: dict = Depends(get_current_user)):
    full = await db.users.find_one({"_id": ObjectId(user["id"])})
    return public_user(full)


# ----------------------------- Profile / KYC -----------------------------
PROFILE_FIELDS = ("name", "mobile", "address", "dob")


async def _apply_profile_update(uid: str, body: ProfileIn, by: str) -> dict:
    upd = {k: v for k, v in body.model_dump().items() if v is not None}
    if "name" in upd and not upd["name"].strip():
        raise HTTPException(status_code=400, detail="Name cannot be empty.")
    if "mobile" in upd:
        upd["mobile"] = _norm_mobile(upd["mobile"])
        if len(upd["mobile"]) != 10:
            raise HTTPException(status_code=400, detail="Please enter a valid 10-digit mobile number.")
        clash = await db.users.find_one({"mobile": {"$regex": f"{upd['mobile']}$"}, "_id": {"$ne": ObjectId(uid)}, "email_verified": True})
        if clash:
            raise HTTPException(status_code=400, detail="This mobile number is already registered with another account.")
    if upd.get("avatar_url") and not upd["avatar_url"].startswith("/api/files/"):
        raise HTTPException(status_code=400, detail="Invalid photo. Please upload again.")
    current = await db.users.find_one({"_id": ObjectId(uid)})
    if not current:
        raise HTTPException(status_code=404, detail="Customer not found")
    changes = {k: {"from": current.get(k, ""), "to": v} for k, v in upd.items() if (current.get(k) or "") != v}
    if changes:
        await db.users.update_one({"_id": ObjectId(uid)}, {"$set": upd, "$push": {"profile_history": {"changes": changes, "at": now_iso(), "by": by}}})
    return await db.users.find_one({"_id": ObjectId(uid)})


@api.put("/profile")
async def update_profile(body: ProfileIn, user: dict = Depends(get_current_user)):
    return public_user(await _apply_profile_update(user["id"], body, "self"))


_VERHOEFF_D = [[0,1,2,3,4,5,6,7,8,9],[1,2,3,4,0,6,7,8,9,5],[2,3,4,0,1,7,8,9,5,6],[3,4,0,1,2,8,9,5,6,7],[4,0,1,2,3,9,5,6,7,8],
               [5,9,8,7,6,0,4,3,2,1],[6,5,9,8,7,1,0,4,3,2],[7,6,5,9,8,2,1,0,4,3],[8,7,6,5,9,3,2,1,0,4],[9,8,7,6,5,4,3,2,1,0]]
_VERHOEFF_P = [[0,1,2,3,4,5,6,7,8,9],[1,5,7,6,2,8,3,0,9,4],[5,8,0,3,7,9,6,1,4,2],[8,9,1,6,0,4,3,5,2,7],[9,4,5,3,1,2,6,8,7,0],
               [4,2,8,6,5,7,3,9,0,1],[2,7,9,3,8,0,6,4,1,5],[7,0,4,6,9,1,3,2,5,8]]


def aadhaar_error(value: str) -> str:
    """Return '' if the Aadhaar number is structurally valid (12 digits, starts 2-9, Verhoeff checksum), else a message."""
    a = re.sub(r"\s", "", value or "")
    if not re.fullmatch(r"\d{12}", a):
        return "Aadhaar must be exactly 12 digits (numbers only)"
    if a[0] in "01":
        return "Invalid Aadhaar number — it cannot start with 0 or 1"
    if len(set(a)) == 1:
        return "Invalid Aadhaar number"
    c = 0
    for i, ch in enumerate(reversed(a)):
        c = _VERHOEFF_D[c][_VERHOEFF_P[i % 8][int(ch)]]
    return "" if c == 0 else "Invalid Aadhaar number — please check the digits and try again"


def pan_error(value: str) -> str:
    p = re.sub(r"\s", "", value or "").upper()
    if not re.fullmatch(r"[A-Z]{5}\d{4}[A-Z]", p):
        return "Invalid PAN format (e.g. ABCPE1234F)"
    if p[3] not in "ABCFGHLJPT":
        return f"Invalid PAN — 4th letter '{p[3]}' is not a valid PAN type (individual PAN has 'P' as 4th letter)"
    if re.match(r"^([A-Z])\1{4}", p) or p[5:9] == "0000":
        return "Invalid PAN number — please check the digits and try again"
    return ""


def _validate_kyc(body: KycIn) -> tuple[str, str, str]:
    pan = body.pan.strip().upper()
    ifsc = body.ifsc.strip().upper()
    acct = re.sub(r"\s", "", body.bank_account)
    if body.bank_account_confirm is not None and re.sub(r"\s", "", body.bank_account_confirm) != acct:
        raise HTTPException(status_code=400, detail="Account numbers do not match. Please re-enter.")
    if pan_error(pan):
        raise HTTPException(status_code=400, detail=pan_error(pan))
    if not re.fullmatch(r"[A-Z]{4}0[A-Z0-9]{6}", ifsc):
        raise HTTPException(status_code=400, detail="Invalid IFSC code (e.g. HDFC0001234)")
    if not re.fullmatch(r"\d{9,18}", acct):
        raise HTTPException(status_code=400, detail="Bank account number must be 9–18 digits")
    if body.aadhaar and aadhaar_error(body.aadhaar):
        raise HTTPException(status_code=400, detail=aadhaar_error(body.aadhaar))
    if body.upi and not re.fullmatch(r"[\w.\-]{2,}@[A-Za-z]{2,}", body.upi.strip()):
        raise HTTPException(status_code=400, detail="Invalid UPI ID (e.g. name@upi)")
    if not body.account_holder.strip():
        raise HTTPException(status_code=400, detail="Account holder name is required")
    return pan, ifsc, acct


KYC_TRACKED = ("pan", "aadhaar", "bank_account", "ifsc", "upi", "account_holder")
IFSC_RE = re.compile(r"^[A-Z]{4}0[A-Z0-9]{6}$")
IFSC_CACHE_DAYS = 30


async def lookup_ifsc_info(code: str) -> dict:
    code = (code or "").strip().upper()
    if not IFSC_RE.fullmatch(code):
        return {"available": False, "reason": "invalid_format", "ifsc": code}
    now = datetime.now(timezone.utc)
    cached = await db.ifsc_cache.find_one({"_id": code})
    if cached and cached.get("available") and str(cached.get("expires_at", "")) > now.isoformat():
        return {"available": True, "source": "cache", "ifsc": code, **{k: cached.get(k) for k in ("bank", "branch", "city", "state")}}
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(4.0, connect=2.0)) as client:
            r = await client.get(f"https://ifsc.razorpay.com/{code}")
        if r.status_code == 404:
            return {"available": False, "reason": "not_found", "ifsc": code}
        r.raise_for_status()
        d = r.json()
        info = {"bank": d.get("BANK"), "branch": d.get("BRANCH"), "city": d.get("CITY"), "state": d.get("STATE")}
        await db.ifsc_cache.replace_one({"_id": code}, {"_id": code, "available": True, **info, "fetched_at": now.isoformat(),
                                                        "expires_at": (now + timedelta(days=IFSC_CACHE_DAYS)).isoformat()}, upsert=True)
        return {"available": True, "source": "razorpay", "ifsc": code, **info}
    except (httpx.HTTPError, ValueError, KeyError):
        if cached and cached.get("available"):
            return {"available": True, "source": "stale_cache", "ifsc": code, **{k: cached.get(k) for k in ("bank", "branch", "city", "state")}}
        return {"available": False, "reason": "lookup_unavailable", "ifsc": code}


@api.get("/ifsc/{code}")
async def ifsc_lookup(code: str, user: dict = Depends(get_current_user)):
    return await lookup_ifsc_info(code[:11])


async def _apply_kyc(uid: str, body: KycIn, by: str, keep_status: Optional[str] = None) -> dict:
    pan, ifsc, acct = _validate_kyc(body)
    ifsc_info = await lookup_ifsc_info(ifsc)
    if not ifsc_info.get("available") and ifsc_info.get("reason") in ("invalid_format", "not_found"):
        raise HTTPException(status_code=400, detail=f"IFSC {ifsc} is not a valid bank branch code. Please check your passbook / cheque and enter the correct IFSC.")
    dup = await db.users.find_one({"kyc.pan": pan, "_id": {"$ne": ObjectId(uid)}})
    if dup:
        raise HTTPException(status_code=400, detail="This PAN is already registered with another account")
    current = await db.users.find_one({"_id": ObjectId(uid)})
    if not current:
        raise HTTPException(status_code=404, detail="Customer not found")
    old_kyc, old_bank = current.get("kyc", {}), current.get("bank", {})
    new_vals = {"pan": pan, "aadhaar": re.sub(r"\s", "", body.aadhaar or ""), "bank_account": acct, "ifsc": ifsc,
                "upi": (body.upi or "").strip(), "account_holder": body.account_holder.strip()}
    old_vals = {"pan": old_kyc.get("pan", ""), "aadhaar": old_kyc.get("aadhaar", ""), "bank_account": old_bank.get("bank_account", ""),
                "ifsc": old_bank.get("ifsc", ""), "upi": old_bank.get("upi", ""), "account_holder": old_bank.get("account_holder", "")}
    changes = {k: {"from": old_vals[k], "to": new_vals[k]} for k in KYC_TRACKED if (old_vals[k] or "") != new_vals[k]}
    status = keep_status or "verified"
    kyc = {**body.model_dump(), **{k: new_vals[k] for k in ("pan", "aadhaar")}, "ifsc": ifsc, "bank_account": acct, "status": status,
           "verified_mode": "admin" if by != "self" else "auto", "submitted_at": old_kyc.get("submitted_at") or now_iso(),
           "reviewed_at": now_iso(), "admin_note": old_kyc.get("admin_note", "") if by != "self" else "", "updated_at": now_iso(), "updated_by": by}
    bank = {"account_holder": new_vals["account_holder"], "bank_account": acct, "ifsc": ifsc, "upi": new_vals["upi"], "upi_qr_url": body.upi_qr_url or ""}
    if ifsc == old_bank.get("ifsc") and old_bank.get("bank_name"):
        bank["bank_name"], bank["branch"] = old_bank.get("bank_name"), old_bank.get("branch", "")
    else:
        info = await lookup_ifsc_info(ifsc)
        bank["bank_name"], bank["branch"] = (info.get("bank") or "", info.get("branch") or "") if info.get("available") else ("", "")
    push = {"kyc_history": {"changes": changes, "status": status, "at": now_iso(), "by": by}} if (changes or not old_kyc.get("pan")) else None
    op = {"$set": {"kyc": kyc, "bank": bank}}
    if push:
        op["$push"] = push
    await db.users.update_one({"_id": ObjectId(uid)}, op)
    return await db.users.find_one({"_id": ObjectId(uid)})


@api.put("/profile/kyc")
async def submit_kyc(body: KycIn, user: dict = Depends(get_current_user)):
    full = await _apply_kyc(user["id"], body, "self")
    await push_service.notify_one({"user_id": user["id"], "title": "KYC Verified ✓", "body": "Your KYC details were verified successfully. Withdrawals are enabled.",
                                       "link": "/app/withdrawals", "type": "kyc", "read": False, "created_at": now_iso()})
    return public_user(full)


# ----------------------------- Categories -----------------------------
@api.get("/categories")
async def list_categories(all: bool = False):
    q = {"is_deleted": False}
    if not all:
        q["enabled"] = True
    cats = await db.categories.find(q).sort("name", 1).to_list(1000)
    return [{"id": str(c["_id"]), "name": c["name"], "slug": c["slug"], "enabled": c.get("enabled", True)} for c in cats]


@api.get("/earn-categories")
async def earn_categories(response: Response, user: dict = Depends(get_current_user)):
    """Dashboard 'Share & Earn' grid: max payout + offer count per category, from live campaigns only (auto-updates)."""
    response.headers["Cache-Control"] = "no-store"
    rows = await db.campaigns.aggregate([
        {"$match": {"status": "live", "offer_enabled": {"$ne": False}}},
        {"$group": {"_id": {"$ifNull": ["$category", ""]}, "max_payout": {"$max": "$payout_amount"}, "count": {"$sum": 1}, "types": {"$addToSet": "$campaign_type"}}},
        {"$sort": {"max_payout": -1}},
    ]).to_list(50)
    cats = {c["name"]: c for c in await db.categories.find({"is_deleted": False, "enabled": True}, {"name": 1, "slug": 1}).to_list(200)}
    out = []
    for r in rows:
        name = r["_id"] or "More Offers"
        out.append({"name": name, "slug": cats.get(name, {}).get("slug", re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")), "max_payout": round(r.get("max_payout") or 0), "count": r["count"], "types": [t for t in r.get("types", []) if t]})
    top = max((o["max_payout"] for o in out), default=0)
    return {"items": out, "top_payout": top, "total_offers": sum(o["count"] for o in out)}


@api.post("/categories")
async def create_category(body: CategoryIn, request: Request, admin: dict = Depends(require_perm("campaigns", "edit"))):
    doc = {"name": body.name, "slug": slugify(body.name), "enabled": body.enabled,
           "is_deleted": False, "created_at": now_iso()}
    res = await db.categories.insert_one(doc)
    await log_activity(admin, "category_created", request, entity_type="category", entity_id=str(res.inserted_id), entity_label=body.name, status="created")
    return {"id": str(res.inserted_id), **{k: doc[k] for k in ("name", "slug", "enabled")}}


@api.put("/categories/{cat_id}")
async def update_category(cat_id: str, body: CategoryUpdate, request: Request, admin: dict = Depends(require_perm("campaigns", "edit"))):
    upd = {k: v for k, v in body.model_dump().items() if v is not None}
    if "name" in upd:
        upd["slug"] = slugify(upd["name"])
    await db.categories.update_one({"_id": ObjectId(cat_id)}, {"$set": upd})
    c = await db.categories.find_one({"_id": ObjectId(cat_id)})
    await log_activity(admin, "category_updated", request, entity_type="category", entity_id=cat_id, entity_label=c["name"], status="updated")
    return {"id": str(c["_id"]), "name": c["name"], "slug": c["slug"], "enabled": c.get("enabled", True)}


@api.delete("/categories/{cat_id}")
async def delete_category(cat_id: str, request: Request, admin: dict = Depends(require_perm("campaigns", "edit"))):
    await db.categories.update_one({"_id": ObjectId(cat_id)}, {"$set": {"is_deleted": True}})
    await log_activity(admin, "category_deleted", request, entity_type="category", entity_id=cat_id, status="deleted")
    return {"message": "Category deleted"}


# ----------------------------- Campaigns -----------------------------
@api.get("/campaigns")
async def list_campaigns(
    search: Optional[str] = None, category: Optional[str] = None,
    campaign_type: Optional[str] = None, status: Optional[str] = None,
    min_payout: Optional[float] = None, admin_view: bool = False,
):
    q = {"is_deleted": False}
    if not admin_view:
        campaign_schedule.maybe_apply(db, announce_campaign_status, _stories_router.sync_campaign_stories)
        q["offer_enabled"] = True
        q["status"] = "live"
    if status and admin_view:
        q["status"] = status
    if category:
        q["category"] = category
    if campaign_type:
        q["campaign_type"] = campaign_type
    if min_payout is not None:
        q["payout_amount"] = {"$gte": min_payout}
    if search:
        rx = {"$regex": re.escape(search), "$options": "i"}
        q["$or"] = [{"offer_name": rx}, {"company": rx}, {"category": rx}]
    items = await db.campaigns.find(q).sort("updated_at", -1).to_list(1000)
    return [campaign_out(c) for c in items]


@api.get("/campaigns/archived")
async def list_archived(admin: dict = Depends(require_perm("campaigns", "view"))):
    items = await db.campaigns.find({"is_deleted": True}).sort("updated_at", -1).to_list(1000)
    return [campaign_out(c) for c in items]


@api.get("/campaigns/slug/{slug}")
async def get_campaign_by_slug(slug: str):
    c = await db.campaigns.find_one({"slug": slug, "is_deleted": False})
    if not c:
        raise HTTPException(status_code=404, detail="Campaign not found")
    return campaign_out(c)


def _primary_link(c: dict) -> Optional[str]:
    links = [l for l in c.get("affiliate_links", []) if l.get("is_active") and l.get("url")]
    if not links:
        return None
    prim = next((l for l in links if l.get("is_primary")), links[0])
    return prim["url"]


@api.get("/go/{slug}")
async def go_affiliate(slug: str, request: Request, background: BackgroundTasks, ref: Optional[str] = None):
    origin = f"{request.headers.get('x-forwarded-proto', request.url.scheme)}://{request.headers.get('x-forwarded-host', request.headers.get('host'))}"
    c, partner, shutdown = await asyncio.gather(
        db.campaigns.find_one({"slug": slug, "is_deleted": False}),
        db.users.find_one({"referral_code": ref, "account_status": {"$nin": ["disabled", "deleted"]}}, {"_id": 1}) if ref else asyncio.sleep(0, result=None),
        shutdown_state(),
    )
    if not c:
        return RedirectResponse(url=f"{origin}/offer-ended", status_code=302)
    if shutdown["active"]:
        return RedirectResponse(url=f"{origin}/maintenance", status_code=302)
    is_live = c.get("status") == "live" and c.get("offer_enabled", True)
    target = _primary_link(c) if is_live else None
    background.add_task(db.clicks.insert_one, {
        "campaign_id": str(c["_id"]), "slug": slug, "ref_code": ref or "",
        "user_id": str(partner["_id"]) if partner else None,
        "redirected_to": target or "", "ip": request.headers.get("x-forwarded-for", request.client.host if request.client else ""),
        "user_agent": request.headers.get("user-agent", "")[:300], "created_at": now_iso(),
    })
    if not is_live:
        return RedirectResponse(url=f"{origin}/offer-ended?c={slug}&s={c.get('status', 'closed')}", status_code=302)
    if any(f.get("enabled") for f in c.get("lead_fields", [])):
        return RedirectResponse(url=f"{origin}/join/{slug}?via=go" + (f"&ref={ref}" if ref else ""), status_code=302)
    return RedirectResponse(url=target or f"{origin}/campaign/{slug}", status_code=302)


def lead_out(l: dict) -> dict:
    return {**{k: v for k, v in l.items() if k not in ("_id", "dup_keys", "submit_key")}, "id": str(l["_id"])}


DUP_FIELDS = (("pan", "PAN"), ("mobile", "Mobile"), ("email", "Email"), ("aadhaar", "Aadhaar"), ("dob", "DOB"), ("name", "Name"))
DUP_STRONG = {"pan", "mobile", "email", "aadhaar"}


def lead_dup_keys(data: dict) -> dict:
    """Normalized identity fields used for campaign-wise duplicate detection."""
    mob = re.sub(r"\D", "", str(data.get("mobile") or ""))
    if len(mob) > 10:
        mob = mob[-10:]
    dob = re.sub(r"[^0-9]", "", str(data.get("dob") or ""))
    return {"pan": re.sub(r"\s", "", str(data.get("pan") or "")).upper(),
            "mobile": mob,
            "email": re.sub(r"\s", "", str(data.get("email") or "")).lower(),
            "aadhaar": re.sub(r"\D", "", str(data.get("aadhaar") or "")),
            "dob": dob,
            "name": re.sub(r"\s+", " ", str(data.get("name") or "")).strip().lower()}


def _dup_match(keys: dict, ck: dict) -> list:
    """Any ONE identity field (mobile / PAN / email / Aadhaar) matching = same person; name alone only counts together with DOB."""
    matched = [(k, label) for k, label in DUP_FIELDS if keys.get(k) and ck.get(k) == keys[k]]
    strong = [k for k, _ in matched if k in DUP_STRONG]
    weak = {k for k, _ in matched if k not in DUP_STRONG}
    if strong or {"name", "dob"} <= weak:
        return matched
    return []


async def find_duplicate_lead(campaign_id: str, keys: dict, exclude_id=None, before: Optional[str] = None):
    """Return (original_lead, matched_field_labels) if an earlier lead in the SAME campaign belongs to the same person."""
    ors = [{f"dup_keys.{k}": keys[k]} for k in DUP_STRONG if keys.get(k)]
    if keys.get("name") and keys.get("dob"):
        ors.append({"dup_keys.name": keys["name"], "dup_keys.dob": keys["dob"]})
    if not ors:
        return None, []
    q: dict = {"campaign_id": campaign_id, "$or": ors, "status": {"$ne": "duplicate"}}
    if exclude_id is not None:
        q["_id"] = {"$ne": exclude_id}
    if before:
        q["created_at"] = {"$lt": before}
    cands = await db.leads.find(q).sort("created_at", 1).to_list(200)
    for c in cands:
        matched = _dup_match(keys, c.get("dup_keys") or lead_dup_keys(c.get("data") or {}))
        if matched:
            return c, [label for _, label in matched]
    return None, []


def _dup_fields(original: dict, matched: list) -> dict:
    return {"status": "duplicate", "account_status": "rejected", "duplicate_of_id": str(original["_id"]), "duplicate_of": original["lead_id"],
            "duplicate_fields": matched, "duplicate_reason": "Duplicate Match: " + " + ".join(matched),
            "reject_reason": f"Duplicate of {original['lead_id']} (same person already submitted in this campaign)",
            "duplicate_original_partner": original.get("partner_name") or "", "duplicate_original_at": original.get("created_at")}


@api.get("/join/{slug}")
async def join_info(slug: str, request: Request, background: BackgroundTasks, ref: Optional[str] = None, via: Optional[str] = None):
    ref = (ref or "").upper()
    c, partner = await asyncio.gather(
        db.campaigns.find_one({"slug": slug, "is_deleted": False}),
        db.users.find_one({"referral_code": ref, "role": "customer", "account_status": {"$nin": ["disabled", "deleted"]}}, {"_id": 1, "name": 1}) if ref else asyncio.sleep(0, result=None),
    )
    if not c or c.get("status") != "live" or not c.get("offer_enabled", True):
        raise HTTPException(status_code=404, detail="Offer not available")
    if via != "go":  # direct /join links (no /api/go hop) record the click here instead
        background.add_task(db.clicks.insert_one, {
            "campaign_id": str(c["_id"]), "slug": slug, "ref_code": ref, "user_id": str(partner["_id"]) if partner else None,
            "redirected_to": "", "ip": request.headers.get("x-forwarded-for", request.client.host if request.client else ""),
            "user_agent": request.headers.get("user-agent", "")[:300], "created_at": now_iso()})
    return {"campaign": {"id": str(c["_id"]), "offer_name": c["offer_name"], "company": c.get("company", ""), "logo_url": c.get("logo_url", ""),
                         "payout_amount": c.get("payout_amount", 0), "customer_benefit": c.get("customer_benefit", ""), "slug": slug,
                         "category": c.get("category", ""), "description": (c.get("description") or "")[:400]},
            "fields": [f for f in c.get("lead_fields", []) if f.get("enabled")],
            "referred_by": _short_name(partner.get("name")) if partner else None, "ref": ref}


@api.post("/leads/{slug}")
async def create_lead(slug: str, body: LeadIn, request: Request):
    if (await shutdown_state())["active"]:
        raise HTTPException(status_code=503, detail={"code": "shutdown", **(await shutdown_state())})
    c = await db.campaigns.find_one({"slug": slug, "is_deleted": False})
    if not c or c.get("status") != "live" or not c.get("offer_enabled", True):
        raise HTTPException(status_code=400, detail="Offer is not active")
    fields = [f for f in c.get("lead_fields", []) if f.get("enabled")]
    data = {f["key"]: str(body.data.get(f["key"], "")).strip() for f in fields}
    missing = [f["label"] for f in fields if f.get("required") and not data.get(f["key"])]
    if missing:
        raise HTTPException(status_code=400, detail=f"Required: {', '.join(missing)}")
    if data.get("mobile"):
        m = re.sub(r"\D", "", data["mobile"])
        if len(m) > 10 and m.startswith(("91", "0")):
            m = m[-10:]
        data["mobile"] = m
        if not re.fullmatch(r"\d{10}", m):
            raise HTTPException(status_code=400, detail="Mobile number must be 10 digits")
    if data.get("email"):
        data["email"] = data["email"].strip().lower()
    if data.get("name"):
        data["name"] = re.sub(r"\s+", " ", data["name"]).strip()
    if data.get("pan"):
        data["pan"] = re.sub(r"\s", "", data["pan"]).upper()
        if pan_error(data["pan"]):
            raise HTTPException(status_code=400, detail=pan_error(data["pan"]))
    if data.get("aadhaar"):
        data["aadhaar"] = re.sub(r"\s", "", data["aadhaar"])
        if aadhaar_error(data["aadhaar"]):
            raise HTTPException(status_code=400, detail=aadhaar_error(data["aadhaar"]))
    if data.get("ifsc"):
        data["ifsc"] = re.sub(r"\s", "", str(data["ifsc"])).upper()
        info = await lookup_ifsc_info(data["ifsc"])
        if not info.get("available") and info.get("reason") in ("invalid_format", "not_found"):
            raise HTTPException(status_code=400, detail=f"IFSC {data['ifsc']} is not a valid bank branch code. Please check and enter the correct IFSC.")
    ref = (body.ref or "").upper()
    partner = await db.users.find_one({"referral_code": ref, "role": "customer", "account_status": {"$nin": ["disabled", "deleted"]}}) if ref else None
    keys = lead_dup_keys(data)
    submit_key = f"{c['_id']}:{hashlib.sha1(json.dumps(keys, sort_keys=True).encode()).hexdigest()[:16]}:{int(datetime.now(timezone.utc).timestamp() // 5)}"
    existing = await db.leads.find_one({"submit_key": submit_key})
    if existing:
        return {"lead_id": existing["lead_id"], "token": existing.get("token", ""), "id": str(existing["_id"]), "redirect_url": _redirect_with_token(c, slug, existing.get("token", "")), "duplicate": existing.get("status") == "duplicate"}
    original, matched = await find_duplicate_lead(str(c["_id"]), keys)
    doc = {"lead_id": f"LD-{uuid.uuid4().hex[:8].upper()}", "token": new_lead_token(), "campaign_id": str(c["_id"]), "campaign_name": c["offer_name"], "slug": slug,
           "campaign_link": _primary_link(c) or "", "ref_code": ref, "partner_id": str(partner["_id"]) if partner else None,
           "partner_name": partner.get("name") if partner else "", "data": data, "customer_name": data.get("name", ""),
           "mobile": data.get("mobile", ""), "email": data.get("email", ""), "status": "pending", "account_status": "pending",
           "reject_reason": "", "ip": request.headers.get("x-forwarded-for", ""), "created_at": now_iso(), "updated_at": now_iso(),
           "dup_keys": keys, "submit_key": submit_key}
    if original is not None:
        doc.update(_dup_fields(original, matched))
    try:
        res = await db.leads.insert_one(doc)
    except DuplicateKeyError:
        existing = await db.leads.find_one({"submit_key": submit_key})
        if not existing:
            doc["token"] = new_lead_token()
            res = await db.leads.insert_one(doc)
        else:
            return {"lead_id": existing["lead_id"], "token": existing.get("token", ""), "id": str(existing["_id"]), "redirect_url": _redirect_with_token(c, slug, existing.get("token", "")), "duplicate": existing.get("status") == "duplicate"}
    if partner:
        await push_service.notify_one({"user_id": str(partner["_id"]), "title": f"New lead on {c['offer_name']}" + (" (duplicate)" if original is not None else ""),
                                           "body": f"{data.get('name') or 'A customer'} submitted details via your link." + (f" Marked duplicate of {original['lead_id']}." if original is not None else ""), "link": "/app/my-leads",
                                           "type": "lead", "read": False, "created_at": now_iso()})
    return {"lead_id": doc["lead_id"], "token": doc["token"], "id": str(res.inserted_id), "redirect_url": _redirect_with_token(c, slug, doc["token"]), "duplicate": original is not None}


@api.get("/my-leads")
async def my_leads(user: dict = Depends(get_current_user)):
    items = await db.leads.find({"partner_id": user["id"]}).sort("created_at", -1).to_list(2000)
    cids = list({l["campaign_id"] for l in items if l.get("campaign_id")})
    camps = await db.campaigns.find({"_id": {"$in": [ObjectId(i) for i in cids if ObjectId.is_valid(i)]}}, {"lead_fields": 1, "campaign_type": 1}).to_list(len(cids) or 1)
    labels = {str(c["_id"]): {f["key"]: f.get("label", f["key"]) for f in c.get("lead_fields", [])} for c in camps}
    ctypes = {str(c["_id"]): c.get("campaign_type") or "" for c in camps}
    out = []
    for l in items:
        o = lead_out(l)
        lm = labels.get(l.get("campaign_id"), {})
        o["campaign_type"] = ctypes.get(l.get("campaign_id"), "")
        o["account_label"] = lead_timeline.account_label(l.get("account_status"), o["campaign_type"])
        o["details"] = [{"key": k, "label": lm.get(k, k.replace("_", " ").title()), "value": v} for k, v in (l.get("data") or {}).items() if v]
        out.append(o)
    return out


async def rescan_duplicates(include_approved: bool = False):
    """Re-check every campaign's existing leads (oldest first) and mark later same-person submissions as duplicate."""
    marked, checked = 0, 0
    async for l in db.leads.find({"status": {"$ne": "duplicate"}}).sort("created_at", 1):
        if not include_approved and l.get("status") == "approved":
            continue
        keys = l.get("dup_keys") or lead_dup_keys(l.get("data") or {})
        checked += 1
        original, matched = await find_duplicate_lead(l["campaign_id"], keys, exclude_id=l["_id"], before=l["created_at"])
        if original is not None:
            await db.leads.update_one({"_id": l["_id"]}, {"$set": {**_dup_fields(original, matched), "dup_keys": keys, "updated_at": now_iso(),
                                                                  "duplicate_marked_by": "rescan", "previous_status": l.get("status"), "previous_account_status": l.get("account_status")}})
            marked += 1
    return {"checked": checked, "marked": marked}


@api.post("/admin/leads/rescan-duplicates")
async def admin_rescan_duplicates(request: Request, include_approved: bool = True, admin: dict = Depends(require_admin)):
    result = await rescan_duplicates(include_approved)
    await log_activity(admin, "leads_duplicate_rescan", request, entity_type="leads", status="done", amount=result["marked"], detail=f"checked {result['checked']}, include_approved={include_approved}")
    return {"message": f"Re-scan complete: {result['marked']} lead(s) marked duplicate out of {result['checked']} checked.", **result}


@api.get("/admin/leads/summary")
async def admin_leads_summary(admin: dict = Depends(require_perm("leads", "view"))):
    rows = await db.leads.aggregate([{"$group": {"_id": {"s": "$status", "a": "$account_status"}, "n": {"$sum": 1}}}]).to_list(50)
    total = sum(r["n"] for r in rows)
    by = lambda key, val: sum(r["n"] for r in rows if r["_id"][key] == val)
    return {"total": total, "approved": by("s", "approved"), "pending": by("s", "pending"), "rejected": by("s", "rejected"),
            "duplicate": by("s", "duplicate"), "in_progress": by("a", "in_progress"), "account_opened": by("a", "account_opened") + by("a", "account_exists"),
            "trade_pending": by("a", "trade_pending"), "trade_done": by("a", "trade_done")}


def _paged(page: int, limit: int) -> tuple[int, int]:
    return max(1, page), max(10, min(limit, 200))


@api.get("/admin/leads")
async def admin_leads(campaign_id: Optional[str] = None, status: Optional[str] = None, account_status: Optional[str] = None,
                      ref: Optional[str] = None, search: Optional[str] = None, date_from: Optional[str] = None,
                      date_to: Optional[str] = None, page: int = 0, limit: int = 50, admin: dict = Depends(require_perm("leads", "view"))):
    q = _lead_query(campaign_id, status, account_status, ref, search, date_from, date_to)
    if page <= 0:
        return [lead_out(l) for l in await db.leads.find(q).sort("created_at", -1).to_list(5000)]
    page, limit = _paged(page, limit)
    total = await db.leads.count_documents(q)
    items = await db.leads.find(q).sort("created_at", -1).skip((page - 1) * limit).limit(limit).to_list(limit)
    return {"items": [lead_out(l) for l in items], "total": total, "page": page, "limit": limit, "pages": max(1, -(-total // limit))}


def _lead_query(campaign_id, status, account_status, ref, search, date_from, date_to) -> dict:
    q: dict = {}
    if campaign_id:
        q["campaign_id"] = campaign_id
    if status:
        q["status"] = status
    if account_status:
        q["account_status"] = account_status
    if ref:
        q["$or"] = [{"ref_code": ref.upper()}, {"partner_name": {"$regex": re.escape(ref), "$options": "i"}}]
    if date_from or date_to:
        q["created_at"] = {**({"$gte": date_from} if date_from else {}), **({"$lte": date_to + "T23:59:59"} if date_to else {})}
    if search:
        rx = {"$regex": re.escape(search), "$options": "i"}
        q["$and"] = [{"$or": [{"customer_name": rx}, {"mobile": rx}, {"email": rx}, {"lead_id": rx}, {"token": rx}, {"campaign_name": rx}, {"partner_name": rx}, {"ref_code": rx}, {"data.pan": rx}]}]
    return q


@api.get("/admin/leads/export")
async def admin_leads_export(format: str = "xlsx", campaign_id: Optional[str] = None, status: Optional[str] = None,
                             account_status: Optional[str] = None, ref: Optional[str] = None, search: Optional[str] = None,
                             date_from: Optional[str] = None, date_to: Optional[str] = None, request: Request = None, admin: dict = Depends(require_perm("leads", "view"))):
    q = _lead_query(campaign_id, status, account_status, ref, search, date_from, date_to)
    await log_activity(admin, "leads_exported", request, entity_type="leads", status="exported", detail=f"format={format} campaign={campaign_id or 'all'} {date_from or ''}..{date_to or ''}")
    items = await db.leads.find(q).sort("created_at", -1).to_list(50000)
    field_keys: list = []
    for l in items:
        for k in (l.get("data") or {}):
            if k not in field_keys:
                field_keys.append(k)
    labels = {k: v for k, v in LEAD_FIELDS} if isinstance(LEAD_FIELDS, list) and LEAD_FIELDS and isinstance(LEAD_FIELDS[0], tuple) else {}
    rows = []
    for l in items:
        row = {"Lead ID": l.get("lead_id", ""), "User Unique ID": l.get("token", ""), "Date": (l.get("created_at") or "")[:10], "Time": (l.get("created_at") or "")[11:19],
               "Campaign": l.get("campaign_name", ""), "Lead Status": l.get("status", ""), "Account Status": l.get("account_status", ""),
               "Duplicate Of": l.get("duplicate_of", ""), "Duplicate Reason": l.get("duplicate_reason", ""),
               "Referred By (Partner)": l.get("partner_name", ""), "Ref Code": l.get("ref_code", "")}
        for k in field_keys:
            row[labels.get(k, k.replace("_", " ").title())] = (l.get("data") or {}).get(k, "")
        row["Reject Reason"] = l.get("reject_reason", "")
        row["Last Updated"] = (l.get("updated_at") or "")[:19].replace("T", " ")
        rows.append(row)
    cols = list(rows[0].keys()) if rows else ["Lead ID", "User Unique ID", "Date", "Campaign", "Lead Status", "Account Status"]
    tag = f"{date_from or 'all'}_to_{date_to or 'all'}"
    fname = f"radhika_leads_{tag}"
    if format == "csv":
        import csv
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
        return Response(content=buf.getvalue(), media_type="text/csv",
                        headers={"Content-Disposition": f"attachment; filename={fname}.csv"})
    buf = xlsx_bytes(rows, cols, "Leads")
    return StreamingResponse(buf, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                             headers={"Content-Disposition": f"attachment; filename={fname}.xlsx"})


@api.patch("/admin/leads/{lid}")
async def admin_update_lead(lid: str, body: LeadStatusIn, request: Request, admin: dict = Depends(require_perm("leads", "edit"))):
    l = await db.leads.find_one({"_id": ObjectId(lid)})
    if not l:
        raise HTTPException(status_code=404, detail="Lead not found")
    upd = {"updated_at": now_iso(), "reviewed_by": admin.get("username") or admin["email"]}
    if l.get("status") == "duplicate" and (body.status or body.account_status):
        raise HTTPException(status_code=400, detail=f"This lead is a system-detected DUPLICATE of {l.get('duplicate_of', 'an earlier lead')}. Its status is locked and cannot be changed.")
    if body.status:
        if body.status not in ("pending", "approved", "rejected"):
            raise HTTPException(status_code=400, detail="Invalid status")
        upd["status"] = body.status
    if body.account_status:
        if body.account_status not in lead_timeline.ACCOUNT_STATUSES:
            raise HTTPException(status_code=400, detail="Invalid account status")
        upd["account_status"] = body.account_status
    if body.reject_reason is not None:
        upd["reject_reason"] = body.reject_reason
    await db.leads.update_one({"_id": l["_id"]}, {"$set": upd, "$push": {"status_history": lead_timeline.history_entry(admin.get("username") or admin["email"], body.status, body.account_status, body.reject_reason or "")}})
    rewards_info = {}
    if l.get("partner_id") and body.status == "approved":
        rewards_info = await rewards_api.on_lead_approved({**l, **upd})
    elif l.get("partner_id") and body.status and body.status != "approved" and l.get("status") == "approved":
        rewards_info = await rewards_api.on_lead_unapproved(l, admin.get("username") or admin["email"])
        if rewards_info.get("cancelled") or rewards_info.get("reversed") or rewards_info.get("extra_reversed"):
            await log_activity(admin, "lead_rewards_reversed", request, entity_type="lead", entity_id=l["lead_id"], entity_label=l.get("customer_name", ""),
                               client_id=l.get("partner_id", ""), client_name=l.get("partner_name", ""), status=body.status,
                               amount=float(rewards_info.get("reversed", 0) + rewards_info.get("extra_reversed", 0)),
                               detail=f"Scratch cards cancelled {rewards_info.get('cancelled', 0)} · reward reversed ₹{rewards_info.get('reversed', 0):g} · extra bonus reversed ₹{rewards_info.get('extra_reversed', 0):g}" + (f" · ₹{rewards_info['pending']:g} pending adjustment" if rewards_info.get("pending") else ""))
    if l.get("partner_id") and (body.status or body.account_status):
        label = lead_timeline.account_label(body.account_status) if body.account_status else body.status.replace("_", " ")
        await push_service.notify_one({"user_id": l["partner_id"], "title": f"Lead {l['lead_id']} {label}",
                                           "body": f"{l.get('customer_name') or 'Customer'} · {l['campaign_name']}" + (f" · {body.reject_reason}" if body.reject_reason else ""),
                                           "link": "/app/my-leads", "type": "lead", "read": False, "created_at": now_iso()})
    await log_activity(admin, "lead_status_updated", request, entity_type="lead", entity_id=l["lead_id"], entity_label=l.get("customer_name", ""),
                       campaign_id=l.get("campaign_id", ""), campaign_name=l.get("campaign_name", ""), client_id=l.get("partner_id", ""), client_name=l.get("partner_name", ""),
                       status=body.account_status or body.status or "", detail=body.reject_reason or "")
    return {**lead_out(await db.leads.find_one({"_id": l["_id"]})), "rewards": rewards_info}


@api.post("/admin/leads/{lid}/fund")
async def admin_fund_lead(lid: str, body: LeadFundIn, request: Request, admin: dict = Depends(require_perm("payments", "edit"))):
    l = await db.leads.find_one({"_id": ObjectId(lid)}) if ObjectId.is_valid(lid) else None
    if not l:
        raise HTTPException(status_code=404, detail="Lead not found")
    if body.amount <= 0:
        raise HTTPException(status_code=400, detail="Amount must be greater than 0")
    if not l.get("partner_id"):
        raise HTTPException(status_code=400, detail="This lead has no referring publisher — no wallet to credit")
    partner = await db.users.find_one({"_id": ObjectId(l["partner_id"])})
    if not partner or partner.get("account_status") == "deleted":
        raise HTTPException(status_code=404, detail="Publisher account not found")
    amount = round(float(body.amount), 2)
    ref_id = f"LF-{uuid.uuid4().hex[:8].upper()}"
    desc = f"Lead {l['lead_id']} payout · {l.get('campaign_name', '')}" + (f" · {body.note.strip()}" if body.note.strip() else "")
    await db.transactions.insert_one({"user_id": l["partner_id"], "amount": amount, "type": "credit", "description": desc, "ref_id": ref_id,
                                      "campaign_id": l.get("campaign_id"), "lead_id": str(l["_id"]), "lead_ref": l["lead_id"], "status": "completed",
                                      "source": "lead_fund", "created_by": admin["email"], "created_at": now_iso()})
    entry = {"amount": amount, "note": body.note.strip(), "ref_id": ref_id, "at": now_iso(), "by": admin["email"]}
    await db.leads.update_one({"_id": l["_id"]}, {"$push": {"fund_history": entry, "status_history": lead_timeline.history_entry(admin["email"], note=f"₹{amount:g} credited · {body.note.strip()}", event="paid")}, "$inc": {"fund_total": amount}, "$set": {"updated_at": now_iso()}})
    await rewards_api.apply_pending_adjustments(l["partner_id"])
    await push_service.notify_one({"user_id": l["partner_id"], "title": f"🎉 Congratulations! ₹{amount:g} added to your wallet",
                                       "body": f"Lead {l['lead_id']} · {l.get('campaign_name', '')} — payout credited by Radhika Traders.", "link": f"/app/my-leads/{l['_id']}",
                                       "type": "wallet", "read": False, "created_at": now_iso()})
    wallet = await compute_wallet(l["partner_id"])
    await log_activity(admin, "lead_fund_added", request, entity_type="lead", entity_id=l["lead_id"], entity_label=l.get("customer_name", ""),
                       campaign_id=l.get("campaign_id", ""), campaign_name=l.get("campaign_name", ""), client_id=l["partner_id"], client_name=partner.get("name", ""),
                       status="credited", amount=amount, detail=f"{ref_id} {body.note.strip()}")
    return {"message": f"₹{amount:g} added to {partner.get('name')}'s wallet", "lead": lead_out(await db.leads.find_one({"_id": l["_id"]})), "wallet": wallet}


@api.get("/my-clicks")
async def my_clicks(user: dict = Depends(get_current_user)):
    rows = await db.clicks.aggregate([
        {"$match": {"user_id": user["id"]}},
        {"$group": {"_id": "$campaign_id", "clicks": {"$sum": 1}}},
    ]).to_list(1000)
    return {"total": sum(r["clicks"] for r in rows), "by_campaign": {r["_id"]: r["clicks"] for r in rows}}


def _normalize_links(links: list) -> list:
    out = []
    for l in links:
        u = (l.get("url") or "").strip()
        if u and not u.lower().startswith(("http://", "https://")):
            u = "https://" + u
        out.append({**l, "url": u})
    return out


@api.get("/campaigns/{cid}")
async def get_campaign(cid: str):
    c = await db.campaigns.find_one({"_id": ObjectId(cid)})
    if not c:
        raise HTTPException(status_code=404, detail="Campaign not found")
    return campaign_out(c)


@api.post("/campaigns")
async def create_campaign(body: CampaignIn, request: Request, background: BackgroundTasks, admin: dict = Depends(require_perm("campaigns", "edit"))):
    doc = body.model_dump()
    doc["affiliate_links"] = _normalize_links(doc.get("affiliate_links", []))
    doc["lead_fields"] = normalize_lead_fields(doc.get("lead_fields"))
    campaign_schedule.normalize_schedule(doc)
    doc["slug"] = await unique_slug(body.offer_name)
    doc["is_deleted"] = False
    doc["created_at"] = now_iso()
    doc["updated_at"] = now_iso()
    res = await db.campaigns.insert_one(doc)
    c = await db.campaigns.find_one({"_id": res.inserted_id})
    if c.get("status") == "live" and c.get("offer_enabled", True):
        background.add_task(announce_campaign_live, c, _origin(request))
    await log_activity(admin, "campaign_created", request, entity_type="campaign", entity_id=str(c["_id"]), entity_label=c["offer_name"],
                       campaign_id=str(c["_id"]), campaign_name=c["offer_name"], status=c.get("status", ""), amount=c.get("payout_amount"))
    return campaign_out(c)


@api.put("/campaigns/{cid}")
async def update_campaign(cid: str, body: CampaignIn, request: Request, background: BackgroundTasks, admin: dict = Depends(require_perm("campaigns", "edit"))):
    doc = body.model_dump()
    doc["affiliate_links"] = _normalize_links(doc.get("affiliate_links", []))
    doc["lead_fields"] = normalize_lead_fields(doc.get("lead_fields"))
    campaign_schedule.normalize_schedule(doc)
    doc["updated_at"] = now_iso()
    current = await db.campaigns.find_one({"_id": ObjectId(cid)})
    if current and current.get("offer_name") != body.offer_name:
        doc["slug"] = await unique_slug(body.offer_name, exclude_id=cid)
    await db.campaigns.update_one({"_id": ObjectId(cid)}, {"$set": doc})
    c = await db.campaigns.find_one({"_id": ObjectId(cid)})
    old_status = (current or {}).get("status")
    if current and old_status != c.get("status") and c.get("status") in ("live", "paused", "closed"):
        background.add_task(announce_campaign_status, c, c["status"], _origin(request))  # status changed from the edit form → same notifications as the outside buttons
    await log_activity(admin, "campaign_updated", request, entity_type="campaign", entity_id=cid, entity_label=c["offer_name"],
                       campaign_id=cid, campaign_name=c["offer_name"], status=c.get("status", ""), amount=c.get("payout_amount"),
                       detail=(f"status {old_status} -> {c['status']} · customers notified" if old_status != c.get("status") else ""))
    return campaign_out(c)


@api.patch("/campaigns/{cid}/status")
async def update_campaign_status(cid: str, request: Request, background: BackgroundTasks, status: str = Query(...), admin: dict = Depends(require_perm("campaigns", "edit"))):
    if status not in ("live", "paused", "closed"):
        raise HTTPException(status_code=400, detail="Invalid status")
    c = await db.campaigns.find_one({"_id": ObjectId(cid)})
    if not c:
        raise HTTPException(status_code=404, detail="Campaign not found")
    old = c.get("status")
    if old == status:
        return {"message": f"Already {status}", "status": status, "notified": False}
    upd = {"status": status, "updated_at": now_iso()}
    note = ""
    if status == "live":
        # Manual re-open wins over the calendar: drop dates that would immediately hide or auto-close it again.
        today = campaign_schedule.ist_today()
        if c.get("end_date") and c["end_date"] < today:
            upd["end_date"] = ""; note = " · expired end date cleared"
        if c.get("start_date") and c["start_date"] > today:
            upd["start_date"] = ""; note += " · future start date cleared"
    await db.campaigns.update_one({"_id": ObjectId(cid)}, {"$set": upd})
    background.add_task(_stories_router.sync_campaign_stories, True)  # live-campaign stories follow the status instantly
    # Email + in-app notice is triggered here, at API level, after the DB write succeeded — every path (UI, API, old or new campaign) notifies.
    background.add_task(announce_campaign_status, c, status, _origin(request))
    await log_activity(admin, "campaign_status_changed", request, entity_type="campaign", entity_id=cid, entity_label=c["offer_name"],
                       campaign_id=cid, campaign_name=c["offer_name"], status=status, detail=f"{old} -> {status} · customers notified in-app (promo emails off){note}")
    return {"message": "Status updated" + note, "status": status, "notified": True}


def _origin(request: Request) -> str:
    return f"{request.headers.get('x-forwarded-proto', request.url.scheme)}://{request.headers.get('x-forwarded-host', request.headers.get('host'))}"


async def _active_customers() -> list:
    return await db.users.find({"role": "customer", "email_verified": True, "account_status": {"$nin": ["disabled", "deleted"]}},
                               {"email": 1, "name": 1, "referral_code": 1}).to_list(10000)


async def _engaged_customers(c: dict, first_live: bool) -> list:
    """Transactional recipients only: customers who actually work this campaign (lead or click). New-campaign mail → customers active in the last 60 days. Capped so one event can never exhaust the shared email quota."""
    cid = str(c["_id"])
    if first_live:
        since = (datetime.now(timezone.utc) - timedelta(days=60)).isoformat()
        ids = set(await db.leads.distinct("partner_id", {"created_at": {"$gte": since}})) | set(await db.clicks.distinct("user_id", {"created_at": {"$gte": since}}))
    else:
        ids = set(await db.leads.distinct("partner_id", {"campaign_id": cid})) | set(await db.clicks.distinct("user_id", {"campaign_id": cid}))
    oids = [ObjectId(i) for i in ids if i and ObjectId.is_valid(i)]
    if not oids:
        return []
    return await db.users.find({"_id": {"$in": oids}, "role": "customer", "email_verified": True, "account_status": {"$nin": ["disabled", "deleted"]}},
                               {"email": 1, "name": 1, "referral_code": 1}).to_list(100)


async def announce_campaign_status(c: dict, status: str, origin: str):
    """In-app notification to every active customer; EMAIL only to engaged customers, queued at low priority so one-to-one mails (OTP, payouts, attendance) always go first."""
    first_live = status == "live" and not c.get("live_announced_at")
    if first_live:
        claimed = await db.campaigns.update_one({"_id": c["_id"], "live_announced_at": {"$exists": False}}, {"$set": {"live_announced_at": now_iso()}})
        first_live = bool(claimed.modified_count)
    customers = await _active_customers()
    word = {"live": "LIVE", "paused": "PAUSED", "closed": "CLOSED"}[status]
    title = f"New Campaign LIVE: {c['offer_name']}" if first_live else f"Campaign {word}: {c['offer_name']}"
    body = (f"Payout Rs.{c.get('payout_amount', 0):g} · {c.get('company', '')}. Grab it and complete maximum eligible conversions!" if first_live else
            {"live": "This campaign is live again — share your link and start earning.", "paused": "Temporarily paused — please hold sharing until it resumes.",
             "closed": "Closed — its link no longer accepts new leads. Approved earnings stay in your wallet."}[status])
    link = f"/campaign/{c['slug']}" if status == "live" else "/app/my-campaigns"
    if customers:
        await push_service.notify_many([{
            "user_id": str(u["_id"]), "title": title, "body": body, "link": link, "type": "campaign_live" if status == "live" else "campaign_status",
            "campaign_id": str(c["_id"]), "status": status, "read": False, "created_at": now_iso()} for u in customers])
    # Promotional (campaign live/pause/close) emails are disabled to save email quota — in-app notification only.
    await db.broadcasts.insert_one({"kind": "campaign_live" if first_live else f"campaign_{status}", "campaign_id": str(c["_id"]), "subject": title, "message": body,
                                    "audience": "all", "recipients": len(customers), "sent": 0, "failed": 0, "queued": 0,
                                    "channels": ["in_app"], "created_at": now_iso()})


async def announce_campaign_live(c: dict, origin: str):
    await announce_campaign_status(c, "live", origin)


@api.post("/cron/email-retry", status_code=202)
async def cron_email_retry(request: Request, background: BackgroundTasks):
    secret = os.environ.get("WEBHOOK_CRON_SECRET", "")
    auth = request.headers.get("authorization", "")
    token = auth[7:] if auth.lower().startswith("bearer ") else ""
    if not secret or not token or not hmac.compare_digest(token, secret):
        raise HTTPException(status_code=401, detail="Unauthorized")
    background.add_task(email_service.process_outbox)
    background.add_task(campaign_schedule.apply_schedule, db, announce_campaign_status, _stories_router.sync_campaign_stories)
    return {"ok": True, "queued": True}


@api.get("/admin/push-log")
async def admin_push_log(limit: int = 150, admin: dict = Depends(require_admin)):
    items = await db.push_log.find({}).sort("created_at", -1).to_list(min(max(limit, 1), 500))
    since = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
    agg = await db.push_log.aggregate([{"$match": {"created_at": {"$gte": since}}}, {"$group": {"_id": None, "sent": {"$sum": "$sent"}, "failed": {"$sum": "$failed"}, "gone": {"$sum": "$gone"}, "events": {"$sum": 1},
                                                                                              "no_device": {"$sum": {"$cond": [{"$eq": ["$devices", 0]}, 1, 0]}}}}]).to_list(1)
    s = agg[0] if agg else {}
    return {"items": [{**{k: v for k, v in i.items() if k != "_id"}, "id": str(i["_id"])} for i in items],
            "sent_24h": s.get("sent", 0), "failed_24h": s.get("failed", 0) + s.get("gone", 0), "events_24h": s.get("events", 0), "no_device_24h": s.get("no_device", 0),
            "subscribed_users": len(await db.push_subscriptions.distinct("user_id"))}


@api.get("/admin/attendance-events")
async def admin_attendance_events(limit: int = 100, admin: dict = Depends(require_admin)):
    items = await db.attendance_events.find({}).sort("created_at", -1).to_list(min(max(limit, 1), 300))
    names = {str(u["_id"]): u.get("name", "") for u in await db.users.find({"_id": {"$in": [ObjectId(i["employee_id"]) for i in items if ObjectId.is_valid(i["employee_id"])]}}, {"name": 1}).to_list(500)}
    return [{**{k: v for k, v in i.items() if k != "_id"}, "id": i["_id"], "employee_name": names.get(i["employee_id"], "")} for i in items]


@api.get("/admin/email-log")
async def admin_email_log(status: Optional[str] = None, q: Optional[str] = None, limit: int = 200, admin: dict = Depends(require_admin)):
    query = {}
    if status in ("sent", "failed", "queued", "expired"):
        query["status"] = status
    if q:
        rx = {"$regex": re.escape(q.strip()), "$options": "i"}
        query["$or"] = [{"to": rx}, {"subject": rx}]
    items = await db.email_log.find(query).sort("created_at", -1).to_list(min(max(limit, 1), 500))
    since = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
    sent24, failed24, queued, expired = await asyncio.gather(db.email_log.count_documents({"status": "sent", "created_at": {"$gte": since}}),
                                                             db.email_log.count_documents({"status": "failed", "created_at": {"$gte": since}}),
                                                             db.email_outbox.count_documents({"status": "queued"}),
                                                             db.email_outbox.count_documents({"status": "expired"}))
    return {"items": [{**{k: v for k, v in i.items() if k != "_id"}, "id": str(i["_id"])} for i in items], "sent_24h": sent24, "failed_24h": failed24, "queued": queued, "expired": expired,
            "queue_max_age_h": email_service.QUEUE_MAX_AGE_H}


@api.post("/admin/email-outbox/expire-all")
async def admin_email_outbox_expire_all(request: Request, admin: dict = Depends(require_admin)):
    """Admin: drop every pending mail in the queue — nothing old will be sent when the provider quota resets."""
    n = await email_service.expire_stale(0, reason=f"cleared by {admin.get('name') or admin['email']} — pending queue emptied, not sent")
    await log_activity(admin, "email_queue_cleared", request, entity_type="email", entity_id="outbox", entity_label=f"{n} mails", status="expired", detail=f"{n} queued mail(s) expired by admin")
    return {"expired": n, "message": f"{n} pending email(s) removed from the queue — they will not be sent"}


@api.patch("/campaigns/{cid}/toggle-offer")
async def toggle_offer(cid: str, request: Request, enabled: bool = Query(...), admin: dict = Depends(require_perm("campaigns", "edit"))):
    await db.campaigns.update_one({"_id": ObjectId(cid)}, {"$set": {"offer_enabled": enabled, "updated_at": now_iso()}})
    c = await db.campaigns.find_one({"_id": ObjectId(cid)}, {"offer_name": 1}) or {}
    await log_activity(admin, "campaign_offer_toggled", request, entity_type="campaign", entity_id=cid, entity_label=c.get("offer_name", ""),
                       campaign_id=cid, campaign_name=c.get("offer_name", ""), status="enabled" if enabled else "disabled")
    return {"message": "Offer updated"}


@api.patch("/admin/campaigns/{cid}/slider")
async def update_slider_settings(cid: str, body: SliderSettingsIn, admin: dict = Depends(require_perm("campaigns", "edit"))):
    upd = {k: v for k, v in body.model_dump().items() if v is not None}
    if not upd or not ObjectId.is_valid(cid):
        raise HTTPException(status_code=400, detail="Nothing to update")
    for k in ("banner_headline", "banner_tagline"):
        if k in upd:
            upd[k] = upd[k].strip()[:120]
    upd["updated_at"] = now_iso()
    res = await db.campaigns.update_one({"_id": ObjectId(cid), "is_deleted": False}, {"$set": upd})
    if not res.matched_count:
        raise HTTPException(status_code=404, detail="Campaign not found")
    return {"message": "Slider settings saved"}


@api.delete("/campaigns/{cid}")
async def archive_campaign(cid: str, request: Request, admin: dict = Depends(require_perm("campaigns", "edit"))):
    await db.campaigns.update_one({"_id": ObjectId(cid)}, {"$set": {"is_deleted": True, "updated_at": now_iso()}})
    c = await db.campaigns.find_one({"_id": ObjectId(cid)}, {"offer_name": 1}) or {}
    await log_activity(admin, "campaign_archived", request, entity_type="campaign", entity_id=cid, entity_label=c.get("offer_name", ""), campaign_id=cid, campaign_name=c.get("offer_name", ""), status="archived")
    return {"message": "Campaign archived"}


@api.post("/campaigns/{cid}/restore")
async def restore_campaign(cid: str, request: Request, admin: dict = Depends(require_perm("campaigns", "edit"))):
    await db.campaigns.update_one({"_id": ObjectId(cid)}, {"$set": {"is_deleted": False, "updated_at": now_iso()}})
    c = await db.campaigns.find_one({"_id": ObjectId(cid)}, {"offer_name": 1}) or {}
    await log_activity(admin, "campaign_restored", request, entity_type="campaign", entity_id=cid, entity_label=c.get("offer_name", ""), campaign_id=cid, campaign_name=c.get("offer_name", ""), status="restored")
    return {"message": "Campaign restored"}


# ----------------------------- Wallet -----------------------------
async def _signup_bonus_log(u: dict, amount: float, status: str, lead: dict, credit_status: str, reason: str = "", ref_id: str = "") -> None:
    await db.signup_bonus_log.insert_one({"user_id": str(u["_id"]), "user_name": u.get("name", ""), "customer_id": u.get("referral_code", ""), "mobile": u.get("mobile", ""),
                                          "email": u.get("email", ""), "amount": amount, "lead_id": lead.get("lead_id", ""), "campaign_name": lead.get("campaign_name", ""),
                                          "approval_status": "approved", "status": status, "wallet_credit_status": credit_status, "reason": reason, "ref_id": ref_id,
                                          "referred": bool(u.get("referred_by_code")), "created_at": now_iso()})


async def _signup_dup(u: dict):
    """Earlier customer account sharing the same mobile / email / PAN → (dup_doc, field) or (None, '')."""
    pan = ((u.get("kyc") or {}).get("pan") or "").upper()
    ors = [{"mobile": u.get("mobile")}] if u.get("mobile") else []
    if u.get("email"):
        ors.append({"email": {"$regex": f"^{re.escape(u['email'])}$", "$options": "i"}})
    if pan:
        ors.append({"kyc.pan": pan})
    dup = await db.users.find_one({"_id": {"$ne": u["_id"]}, "role": "customer", "created_at": {"$lt": u.get("created_at", "")}, "$or": ors}) if ors else None
    if not dup:
        dd = await _device_dup(u)
        return (dd, "device") if dd else (None, "")
    f = "mobile" if dup.get("mobile") == u.get("mobile") else "email" if (dup.get("email") or "").lower() == (u.get("email") or "").lower() else "PAN"
    return dup, f


async def _has_signup_bonus(user_id: str) -> bool:
    return bool(await db.transactions.find_one({"user_id": user_id, "$or": [{"signup_bonus_for": user_id}, {"type": "bonus"}, {"ref_id": {"$regex": "^SB-"}}]}))


def _promised_bonus(u: dict, s: dict) -> float:
    """Amount promised to THIS customer at signup time (frozen in users.welcome); falls back to current setting for older accounts."""
    w = u.get("welcome") or {}
    if "signup_bonus" in w:
        return float(w.get("signup_bonus") or 0)
    return float(s["signup_bonus"] or 0) if s["signup_bonus_enabled"] else 0.0


async def lock_signup_bonus(u: dict) -> str:
    """Show the Signup Bonus in the customer's Bonus Wallet (locked, not withdrawable) right after signup. Returns locked|exists|off|duplicate."""
    if not u or u.get("role") != "customer":
        return "off"
    s = await get_settings()
    amount = _promised_bonus(u, s)
    if amount <= 0:
        return "off"
    uid = str(u["_id"])
    if u.get("signup_bonus_paid") or await _has_signup_bonus(uid):
        return "exists"
    dup, _ = await _signup_dup(u)
    if dup:
        return "duplicate"
    try:
        await db.transactions.insert_one({"user_id": uid, "amount": amount, "type": "bonus", "status": "locked", "source": "signup_bonus", "signup_bonus_for": uid,
                                          "description": "Signup Bonus — unlocks to Main Wallet after your first approved lead", "ref_id": f"SB-{uuid.uuid4().hex[:8].upper()}", "created_at": now_iso()})
    except DuplicateKeyError:
        return "exists"
    return "locked"


async def grant_signup_bonus(user_id: str, lead: dict) -> None:
    """Credit the configured Signup Bonus to the user's main wallet exactly once, after their first approved lead. Server-side only."""
    s = await get_settings()
    u = await db.users.find_one({"_id": ObjectId(user_id)}) if ObjectId.is_valid(user_id) else None
    if not u or u.get("role") != "customer":
        return
    amount = _promised_bonus(u, s)
    if amount <= 0:
        return  # nothing promised to this customer → nothing credited, nothing logged as pending
    if u.get("signup_bonus_paid") or await _has_signup_bonus(user_id):
        return  # already received (new flow or legacy locked bonus) — never twice
    if await db.signup_bonus_log.find_one({"user_id": user_id, "status": "not_eligible"}):
        return  # already evaluated and rejected; do not re-log on every approval
    dup, f = await _signup_dup(u)
    if dup:
        await _signup_bonus_log(u, amount, "not_eligible", lead, "not_credited", f"Duplicate account — same {f} as {dup.get('referral_code') or dup.get('email')}")
        return
    ref_id = f"SB-{uuid.uuid4().hex[:8].upper()}"
    try:
        await db.transactions.insert_one({"user_id": user_id, "amount": amount, "type": "credit", "status": "completed", "source": "signup_bonus", "signup_bonus_for": user_id,
                                          "description": "Signup Bonus", "ref_id": ref_id, "campaign_id": lead.get("campaign_id"), "created_at": now_iso()})
    except DuplicateKeyError:
        return
    await db.users.update_one({"_id": u["_id"]}, {"$set": {"signup_bonus_paid": True, "signup_bonus_paid_at": now_iso(), "signup_bonus_ref": ref_id}})
    await _signup_bonus_log(u, amount, "credited", lead, "credited", "", ref_id)
    await push_service.notify_one({"user_id": user_id, "title": f"₹{amount:g} Signup Bonus credited", "body": f"Your lead {lead.get('lead_id', '')} was approved, so your Signup Bonus is now in your main wallet.",
                                       "link": "/app/wallet", "type": "wallet", "read": False, "created_at": now_iso()})


@api.get("/admin/signup-bonus/log")
async def admin_signup_bonus_log(status: Optional[str] = None, admin: dict = Depends(require_perm("payments", "view"))):
    q = {"status": status} if status else {}
    items = await db.signup_bonus_log.find(q).sort("created_at", -1).to_list(2000)
    s = await get_settings()
    return {"enabled": s["signup_bonus_enabled"], "amount": s["signup_bonus"], "credited_total": round(sum(i["amount"] for i in items if i["status"] == "credited"), 2),
            "items": [{**{k: v for k, v in i.items() if k != "_id"}, "id": str(i["_id"])} for i in items]}


async def unlock_signup_bonus(user_id: str, lead: Optional[dict] = None) -> str:
    """First approved lead → move the locked Signup Bonus from Bonus Wallet to Main Wallet (once). Returns credited|cancelled|none."""
    locked = await db.transactions.find({"user_id": user_id, "type": "bonus", "status": "locked"}).to_list(50)
    if not locked:
        return "none"
    u = await db.users.find_one({"_id": ObjectId(user_id)}) if ObjectId.is_valid(user_id) else None
    if not u:
        return "none"
    total = sum(t["amount"] for t in locked)
    lead = lead or {}
    dup, f = await _signup_dup(u)
    if dup:
        await db.transactions.update_many({"user_id": user_id, "type": "bonus", "status": "locked"},
                                          {"$set": {"status": "cancelled", "cancelled_at": now_iso(), "description": "Signup Bonus cancelled — duplicate account"}})
        await _signup_bonus_log(u, total, "not_eligible", lead, "not_credited", f"Duplicate account — same {f} as {dup.get('referral_code') or dup.get('email')}")
        return "cancelled"
    await db.transactions.update_many({"user_id": user_id, "type": "bonus", "status": "locked"},
                                      {"$set": {"type": "credit", "status": "completed", "unlocked_at": now_iso(), "campaign_id": lead.get("campaign_id"),
                                                "description": "Signup Bonus — first lead approved"}})
    await db.users.update_one({"_id": u["_id"]}, {"$set": {"signup_bonus_paid": True, "signup_bonus_paid_at": now_iso(), "signup_bonus_ref": locked[0].get("ref_id", "")}})
    await _signup_bonus_log(u, total, "credited", lead, "credited", "", locked[0].get("ref_id", ""))
    await push_service.notify_one({"user_id": user_id, "title": f"₹{total:g} Signup Bonus moved to Main Wallet",
                                       "body": "Congratulations! Your first lead was approved, so your Signup Bonus is now withdrawable.",
                                       "link": "/app/wallet", "type": "wallet", "read": False, "created_at": now_iso()})
    return "credited"


@api.post("/admin/signup-bonus/backfill")
async def admin_signup_bonus_backfill(request: Request, admin: dict = Depends(require_admin)):
    """Give the Signup Bonus to every verified customer who never received it: locked in Bonus Wallet, or credited if they already have an approved lead."""
    s = await get_settings()
    if not s["signup_bonus_enabled"] or float(s["signup_bonus"] or 0) <= 0:
        raise HTTPException(status_code=400, detail="Turn ON the Signup Bonus and set an amount first")
    out = {"locked": 0, "credited": 0, "duplicate": 0, "already_had": 0, "amount": s["signup_bonus"]}
    async for u in db.users.find({"role": "customer", "email_verified": True, "account_status": {"$ne": "deleted"}}):
        uid = str(u["_id"])
        r = await lock_signup_bonus(u)
        if r == "exists":
            out["already_had"] += 1
            continue
        if r == "duplicate":
            out["duplicate"] += 1
            continue
        if r != "locked":
            continue
        out["locked"] += 1
    await log_activity(admin, "signup_bonus_backfill", request, entity_type="settings", status="done", amount=float(s["signup_bonus"]),
                       detail=f"Locked {out['locked']} · Credited {out['credited']} · Duplicate {out['duplicate']} · Already had {out['already_had']}")
    return out


async def compute_wallet(user_id: str) -> dict:
    txns, wds, cards = await asyncio.gather(
        db.transactions.find({"user_id": user_id}, {"amount": 1, "type": 1, "status": 1, "source": 1}).to_list(5000),
        db.withdrawals.find({"user_id": user_id}, {"amount": 1, "status": 1}).to_list(5000),
        db.scratch_cards.find({"user_id": user_id, "status": "scratched", "kind": {"$ne": "extra"}}, {"amount": 1}).to_list(5000))
    total_credited = sum(t["amount"] for t in txns if t["type"] == "credit")
    total_debited = sum(t["amount"] for t in txns if t["type"] == "debit")
    # Reversals / admin deductions carry a `source`; withdrawal-paid debits do not. Earnings exclude the former.
    adjust_debits = sum(t["amount"] for t in txns if t["type"] == "debit" and t.get("source"))
    bonus_total = sum(t["amount"] for t in txns if t["type"] == "bonus" and t.get("status") == "locked")
    bonus_released = sum(c["amount"] for c in cards)
    bonus_locked = max(0.0, bonus_total - bonus_released)
    total_withdrawn = sum(w["amount"] for w in wds if w["status"] == "paid")
    pending_withdrawal = sum(w["amount"] for w in wds if w["status"] in ("pending", "approved"))
    # Paid withdrawals are already recorded as debit transactions, so they are
    # included in total_debited. Only subtract pending (not-yet-debited) amounts here.
    balance = total_credited - total_debited - pending_withdrawal
    return {
        "balance": round(balance, 2),
        "total_earnings": round(total_credited - adjust_debits, 2),
        "total_credited": round(total_credited, 2),
        "total_withdrawn": round(total_withdrawn, 2),
        "pending_withdrawal": round(pending_withdrawal, 2),
        "bonus_locked": round(bonus_locked, 2),
        "bonus_total": round(bonus_total, 2),
        "bonus_released": round(bonus_released, 2),
    }


@api.get("/wallet")
async def get_wallet(user: dict = Depends(get_current_user)):
    w = await compute_wallet(user["id"])
    sb = await db.transactions.find_one({"user_id": user["id"], "$or": [{"signup_bonus_for": user["id"]}, {"ref_id": {"$regex": "^SB-"}}, {"type": "bonus"}]}, sort=[("created_at", -1)])
    if sb and sb.get("status") == "locked":
        st = "locked" if w["bonus_locked"] > 0 else "released"
    elif sb and sb.get("status") == "completed":
        st = "credited"
    elif sb and sb.get("status") == "cancelled":
        st = "not_eligible"
    else:
        s = await get_settings()
        full = await db.users.find_one({"_id": ObjectId(user["id"])}) or {}
        promised = _promised_bonus(full, s)
        if promised > 0 and "signup_bonus" not in (full.get("welcome") or {}):
            await db.users.update_one({"_id": full["_id"]}, {"$set": {"welcome.signup_bonus": promised}})  # freeze once, never follows setting changes
        lock = await lock_signup_bonus(full) if promised > 0 else "off"
        if lock in ("locked", "exists"):
            return await get_wallet(user)
        st = "not_eligible" if lock == "duplicate" else "pending" if promised > 0 else "off"
        promised = 0 if lock == "duplicate" else promised
    amt = float(sb["amount"]) if sb else promised
    w["signup_bonus"] = {"status": st, "amount": round(float(amt or 0), 2), "ref_id": (sb or {}).get("ref_id", ""), "credited_at": (sb or {}).get("unlocked_at", ""),
                         "total": w["bonus_total"], "released": w["bonus_released"], "remaining": w["bonus_locked"]}
    return w


async def _scan_double_payouts():
    """Find joins where the referrer got BOTH the standard referral bonus (REF-) and the dedicated payout (DREF-)."""
    refs = await db.transactions.find({"type": "credit", "ref_id": {"$regex": "^REF-"}, "description": {"$regex": "^Referral bonus - "}}).to_list(100000)
    drefs = await db.transactions.find({"type": "credit", "ref_id": {"$regex": "^DREF-"}}).to_list(100000)
    reversed_ids = {t.get("reverses") for t in await db.transactions.find({"reverses": {"$exists": True}}, {"reverses": 1}).to_list(100000)}
    dmap: dict = {}
    for d in drefs:
        joiner = d.get("description", "").replace("Dedicated referral payout - ", "").replace(" joined", "").strip().lower()
        dmap.setdefault((d["user_id"], joiner), []).append(d)
    rows = []
    for r in refs:
        joiner = r.get("description", "").replace("Referral bonus - ", "").replace(" joined", "").strip().lower()
        matches = [d for d in dmap.get((r["user_id"], joiner), []) if abs((datetime.fromisoformat(d["created_at"]) - datetime.fromisoformat(r["created_at"])).total_seconds()) < 3600]
        if not matches:
            continue
        rows.append({"user_id": r["user_id"], "joiner": joiner.title(), "ref_id": r["ref_id"], "ref_amount": float(r["amount"]), "dref_id": matches[0]["ref_id"],
                     "dref_amount": float(matches[0]["amount"]), "paid_at": r["created_at"], "already_reversed": r["ref_id"] in reversed_ids})
    users = {str(u["_id"]): u for u in await db.users.find({"_id": {"$in": [ObjectId(x["user_id"]) for x in rows if ObjectId.is_valid(x["user_id"])]}}, {"name": 1, "mobile": 1, "referral_code": 1}).to_list(10000)}
    wallets = {}
    for x in rows:
        u = users.get(x["user_id"], {})
        if x["user_id"] not in wallets:
            wallets[x["user_id"]] = await compute_wallet(x["user_id"])
        w = wallets[x["user_id"]]
        x.update({"name": u.get("name", ""), "mobile": u.get("mobile", ""), "customer_id": u.get("referral_code", ""), "balance": w["balance"], "pending_withdrawal": w["pending_withdrawal"]})
    rows.sort(key=lambda x: x["paid_at"], reverse=True)
    return rows


@api.get("/admin/wallets/double-payouts")
async def admin_double_payouts(admin: dict = Depends(require_admin)):
    rows = await _scan_double_payouts()
    open_rows = [r for r in rows if not r["already_reversed"]]
    return {"items": rows, "open_count": len(open_rows), "open_total": round(sum(r["ref_amount"] for r in open_rows), 2)}


@api.post("/admin/wallets/double-payouts/reverse")
async def admin_reverse_double_payouts(request: Request, admin: dict = Depends(require_admin)):
    rows = [r for r in await _scan_double_payouts() if not r["already_reversed"]]
    done, partial, skipped = [], [], []
    for r in rows:
        w = await compute_wallet(r["user_id"])
        avail = max(w["balance"], 0)  # pending withdrawals are already excluded from balance — never touched
        amt = round(min(r["ref_amount"], avail), 2)
        if amt <= 0:
            skipped.append(r["ref_id"])
            continue
        ref_id = f"RVS-{uuid.uuid4().hex[:8].upper()}"
        await db.transactions.insert_one({"user_id": r["user_id"], "amount": amt, "type": "debit", "status": "completed", "source": "admin_adjust", "mode": "deduct",
                                          "description": f"Wallet adjustment (deducted) · Reversal of double referral payout {r['ref_id']} ({r['joiner']} joined — dedicated payout {r['dref_id']} already paid)",
                                          "ref_id": ref_id, "reverses": r["ref_id"], "campaign_id": None, "created_by": admin.get("username") or admin["email"], "created_at": now_iso()})
        after = await compute_wallet(r["user_id"])
        await db.wallet_adjustments.insert_one({"user_id": r["user_id"], "customer_name": r["name"], "mode": "deduct", "amount": amt, "reason": f"Double referral payout reversal ({r['ref_id']})",
                                                "ref_id": ref_id, "balance_before": w["balance"], "balance_after": after["balance"], "admin_id": admin["id"], "admin_email": admin["email"], "created_at": now_iso()})
        await log_activity(admin, "double_payout_reversed", request, entity_type="wallet", entity_id=ref_id, entity_label=r["name"], client_id=r["user_id"], client_name=r["name"],
                           status="deduct", amount=amt, detail=f"{r['ref_id']} for {r['joiner']} · ₹{w['balance']:g} → ₹{after['balance']:g}")
        await push_service.notify_one({"user_id": r["user_id"], "title": f"Wallet adjusted −₹{amt:g}", "body": f"Duplicate referral payout {r['ref_id']} reversed · Balance now ₹{after['balance']:g}",
                                       "link": "/app/wallet", "type": "wallet", "read": False, "created_at": now_iso()})
        (done if amt >= r["ref_amount"] - 0.001 else partial).append(ref_id)
    return {"message": f"Reversed {len(done)} extra payout(s)" + (f", {len(partial)} partially (low balance)" if partial else "") + (f", {len(skipped)} skipped (no available balance — pending withdrawal untouched)" if skipped else "") + ".",
            "reversed": len(done), "partial": len(partial), "skipped": len(skipped)}


async def wallet_rows(show: str = "holding") -> dict:
    tx = await db.transactions.aggregate([{"$group": {"_id": {"u": "$user_id", "t": "$type"}, "s": {"$sum": "$amount"}, "last": {"$max": "$created_at"}}}]).to_list(100000)
    adj = await db.transactions.aggregate([{"$match": {"type": "debit", "source": {"$exists": True, "$ne": None}}}, {"$group": {"_id": "$user_id", "s": {"$sum": "$amount"}}}]).to_list(100000)
    wd = await db.withdrawals.aggregate([{"$group": {"_id": {"u": "$user_id", "s": "$status"}, "s": {"$sum": "$amount"}, "last": {"$max": "$created_at"}}}]).to_list(100000)
    agg: dict = {}
    for r in tx:
        a = agg.setdefault(r["_id"]["u"], {"credit": 0, "debit": 0, "adjust": 0, "pending": 0, "paid": 0, "last_credit": "", "last_wd": ""})
        if r["_id"]["t"] in ("credit", "debit"):
            a[r["_id"]["t"]] += r["s"]
        if r["_id"]["t"] == "credit":
            a["last_credit"] = max(a["last_credit"], r["last"] or "")
    for r in adj:
        if r["_id"] in agg:
            agg[r["_id"]]["adjust"] += r["s"]
    for r in wd:
        a = agg.setdefault(r["_id"]["u"], {"credit": 0, "debit": 0, "adjust": 0, "pending": 0, "paid": 0, "last_credit": "", "last_wd": ""})
        if r["_id"]["s"] in ("pending", "approved"):
            a["pending"] += r["s"]
        if r["_id"]["s"] == "paid":
            a["paid"] += r["s"]
            a["last_wd"] = max(a["last_wd"], r["last"] or "")
    ids = [ObjectId(u) for u in agg if ObjectId.is_valid(u)]
    users = {str(u["_id"]): u for u in await db.users.find({"_id": {"$in": ids}, "role": "customer"},
                                                            {"name": 1, "mobile": 1, "email": 1, "referral_code": 1, "kyc": 1, "account_status": 1}).to_list(100000)}
    rows = []
    for uid, a in agg.items():
        u = users.get(uid)
        if not u:
            continue
        balance = round(a["credit"] - a["debit"] - a["pending"], 2)
        pending = round(a["pending"], 2)
        if show == "holding" and balance <= 0 and pending <= 0:
            continue
        k = u.get("kyc") or {}
        rows.append({"user_id": uid, "name": u.get("name"), "mobile": u.get("mobile", ""), "email": u.get("email", ""), "customer_id": u.get("referral_code", ""),
                     "account_status": u.get("account_status", "active"), "kyc_status": k.get("status", "not_submitted"),
                     "bank_account": k.get("bank_account", ""), "ifsc": k.get("ifsc", ""), "account_holder": k.get("account_holder", ""), "upi": k.get("upi", ""),
                     "balance": balance, "pending_withdrawal": pending, "total_earned": round(a["credit"] - a["adjust"], 2), "total_withdrawn": round(a["paid"], 2),
                     "last_credit_at": a["last_credit"], "last_paid_at": a["last_wd"]})
    rows.sort(key=lambda r: (r["balance"] + r["pending_withdrawal"]), reverse=True)
    return {"items": rows, "summary": {"customers": len(rows), "total_balance": round(sum(r["balance"] for r in rows), 2),
                                       "total_pending": round(sum(r["pending_withdrawal"] for r in rows), 2),
                                       "total_liability": round(sum(r["balance"] + r["pending_withdrawal"] for r in rows), 2)}}


@api.get("/admin/wallets")
async def admin_wallets(show: str = "holding", admin: dict = Depends(require_perm("payments", "view"))):
    return await wallet_rows(show)


@api.get("/wallet/transactions")
async def get_transactions(user: dict = Depends(get_current_user)):
    txns = await db.transactions.find({"user_id": user["id"]}).sort("created_at", -1).to_list(5000)
    return [{**{k: v for k, v in t.items() if k != "_id"}, "id": str(t["_id"])} for t in txns]


def _short_name(name: str) -> str:
    parts = (name or "Partner").strip().split()
    return parts[0] + (f" {parts[-1][0]}." if len(parts) > 1 else "")


def _mask_name(name: str) -> str:
    """'harish bhati' -> 'Ha••••••••ti' — first 2 + last 2 letters only."""
    n = " ".join((name or "Partner").strip().split()).title()
    if len(n) <= 4:
        return n[0] + "•••"
    return n[:2] + "•" * min(len(n) - 4, 8) + n[-2:]


@api.get("/leaderboard")
async def leaderboard(user: dict = Depends(get_current_user)):
    now = datetime.now(timezone.utc)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0).isoformat()
    pipeline = [
        {"$match": {"type": "credit", "created_at": {"$gte": month_start}}},
        {"$group": {"_id": "$user_id", "earned": {"$sum": "$amount"}, "count": {"$sum": 1}}},
        {"$sort": {"earned": -1}},
    ]
    rows = await db.transactions.aggregate(pipeline).to_list(500)
    ids = [ObjectId(r["_id"]) for r in rows if ObjectId.is_valid(r["_id"])]
    users = {str(u["_id"]): u for u in await db.users.find({"_id": {"$in": ids}}, {"name": 1, "role": 1}).to_list(500)}
    ranked = []
    for r in rows:
        u = users.get(r["_id"])
        if not u or u.get("role") != "customer":
            continue
        ranked.append({"user_id": r["_id"], "name": _mask_name(u.get("name")), "full_name": " ".join((u.get("name") or "Partner").split()).title(), "earned": round(r["earned"], 2), "count": r["count"]})
    me = next(({"rank": i + 1, **r} for i, r in enumerate(ranked) if r["user_id"] == user["id"]), None)
    top = [{"rank": i + 1, "name": r["full_name"] if r["user_id"] == user["id"] else r["name"], "earned": r["earned"], "count": r["count"], "is_me": r["user_id"] == user["id"]}
           for i, r in enumerate(ranked[:10])]
    return {"month": now.strftime("%B %Y"), "top": top, "me": me and {"rank": me["rank"], "earned": me["earned"], "count": me["count"]}, "total_partners": len(ranked)}


# ----------------------------- Withdrawals -----------------------------
@api.post("/withdrawals")
async def request_withdrawal(body: WithdrawIn, request: Request, background: BackgroundTasks, user: dict = Depends(get_current_user)):
    settings = await get_settings()
    is_open, reason = withdrawals_open(settings)
    if not is_open:
        raise HTTPException(status_code=403, detail=reason)
    full = await db.users.find_one({"_id": ObjectId(user["id"])})
    if full.get("kyc", {}).get("status") != "verified":
        raise HTTPException(status_code=400, detail="Your KYC must be verified by Radhika Traders before withdrawal")
    await require_txn_password(user["id"], body.transaction_password, request)
    min_wd = settings["min_withdrawal"]
    if body.amount < min_wd:
        raise HTTPException(status_code=400, detail=f"Minimum withdrawal is Rs.{int(min_wd)}")
    wallet = await compute_wallet(user["id"])
    if body.amount > wallet["balance"]:
        raise HTTPException(status_code=400, detail="Insufficient available balance")
    bank = full.get("bank", {}) or {}
    details = (body.details or "").strip()
    if not details:
        details = bank.get("upi", "") if body.method == "UPI" else bank.get("bank_account", "")
    if not details:
        raise HTTPException(status_code=400, detail="Please enter your UPI ID or bank account number")
    doc = {
        "user_id": user["id"], "user_name": full.get("name"), "user_email": full.get("email"),
        "user_mobile": full.get("mobile", ""),
        "amount": body.amount, "method": body.method, "details": details,
        "payout_info": {
            "account_holder": bank.get("account_holder", ""), "bank_account": bank.get("bank_account", ""),
            "ifsc": bank.get("ifsc", ""), "upi": bank.get("upi", ""), "upi_qr_url": bank.get("upi_qr_url", ""),
            "bank_name": bank.get("bank_name", ""), "branch": bank.get("branch", ""),
            "pan": full.get("kyc", {}).get("pan", ""),
        },
        "status": "pending", "admin_note": "", "created_at": now_iso(), "updated_at": now_iso(),
    }
    res = await db.withdrawals.insert_one(doc)
    wid = str(res.inserted_id)
    background.add_task(_notify_admin_withdrawal, {**doc, "id": wid}, full.get("referral_code", ""), _origin(request))
    return {**{k: v for k, v in doc.items() if k != "_id"}, "id": wid}


async def _notify_admin_withdrawal(w: dict, customer_id: str, origin: str):
    when = datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%d %B %Y, %I:%M %p IST")
    link = staff_gates.link(origin, "admin", f"/admin/withdrawals?highlight={w['id']}")
    admins = await db.users.find({"role": "admin", "account_status": {"$ne": "deleted"}}, {"email": 1, "_id": 1}).to_list(50)
    # in-app + push alert first (never blocked by email failures): admins + employees who can see/handle withdrawals
    staff = await db.users.find({"role": "employee", "account_status": {"$nin": ["deleted", "disabled", "inactive", "deactivated"]}, "permissions.withdrawals": {"$in": ["view", "edit"]}}, {"_id": 1}).to_list(200)
    recipients = [str(a["_id"]) for a in admins] + [str(e["_id"]) for e in staff]
    if recipients:
        await push_service.notify_many([{"user_id": uid, "title": f"New withdrawal request ₹{w['amount']:g}",
                                             "body": f"{w.get('user_name')} ({customer_id}) · {w.get('method')} · Pending", "link": f"/admin/withdrawals?highlight={w['id']}",
                                             "type": "withdrawal", "read": False, "created_at": now_iso()} for uid in recipients])
    emails = {a["email"] for a in admins if a.get("email")} | {os.environ.get("ADMIN_EMAIL", "").lower(), contact_settings.CONTACT["owner_email"]} - {""}
    for email in emails:
        try:
            await send_admin_withdrawal_alert(email, w, customer_id, when, link)
        except Exception as e:
            logger.warning("withdrawal alert email to %s failed: %s", email, e)


@api.get("/withdrawals")
async def my_withdrawals(user: dict = Depends(get_current_user)):
    items = await db.withdrawals.find({"user_id": user["id"]}).sort("created_at", -1).to_list(5000)
    return [{**{k: v for k, v in w.items() if k != "_id"}, "id": str(w["_id"])} for w in items]


def _withdrawal_filter(status: Optional[str], from_date: Optional[str], to_date: Optional[str], q: Optional[str]) -> tuple:
    """Returns (base_filter_without_status, filter_with_status). Date filter = IST calendar days on UTC ISO created_at — read-only."""
    base: dict = {}
    rng = {}
    try:
        if from_date:
            rng["$gte"] = datetime.strptime(from_date, "%Y-%m-%d").replace(tzinfo=IST).astimezone(timezone.utc).isoformat()
        if to_date:
            rng["$lt"] = (datetime.strptime(to_date, "%Y-%m-%d").replace(tzinfo=IST) + timedelta(days=1)).astimezone(timezone.utc).isoformat()
    except ValueError:
        raise HTTPException(status_code=400, detail="Dates must be YYYY-MM-DD")
    if rng:
        base["created_at"] = rng
    if q and q.strip():
        term = re.escape(q.strip()[:60])
        rx = {"$regex": term, "$options": "i"}
        ors = [{"user_name": rx}, {"user_email": rx}, {"utr": rx}]
        hexpart = re.sub(r"^wd-?", "", q.strip(), flags=re.I)
        if re.fullmatch(r"[0-9a-fA-F]{4,24}", hexpart):
            ors.append({"$expr": {"$regexMatch": {"input": {"$toString": "$_id"}, "regex": f"^{hexpart.lower()}"}}})
        base["$or"] = ors
    qry = dict(base)
    if status:
        qry["status"] = status
    return base, qry


@api.get("/admin/withdrawals/export")
async def export_withdrawals(format: str = "excel", status: Optional[str] = None, from_date: Optional[str] = None, to_date: Optional[str] = None, q: Optional[str] = None,
                             admin: dict = Depends(require_perm("withdrawals", "view"))):
    _, qry = _withdrawal_filter(status, from_date, to_date, q)
    items = await db.withdrawals.find(qry).sort("created_at", -1).to_list(10000)
    uids = [ObjectId(w["user_id"]) for w in items if ObjectId.is_valid(str(w.get("user_id", "")))]
    codes = {str(u["_id"]): u.get("referral_code", "") for u in await db.users.find({"_id": {"$in": uids}}, {"referral_code": 1}).to_list(10000)} if uids else {}
    cols = ["Request ID", "Date (IST)", "Customer", "Email", "Customer ID", "Amount", "Method", "Payout Details", "Status", "UTR / Ref", "Admin Note", "Updated (IST)"]
    def ist(s):
        try:
            return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(IST).strftime("%d-%m-%Y %H:%M") if s else ""
        except Exception:
            return s or ""
    rows = []
    for w in items:
        pi = w.get("payout_info") or {}
        details = pi.get("upi") or pi.get("upi_id") or " / ".join(str(pi.get(k, "")) for k in ("account_holder", "account_number", "ifsc", "bank_name") if pi.get(k))
        rows.append({"Request ID": f"WD-{str(w['_id'])[:8]}", "Date (IST)": ist(w.get("created_at")), "Customer": w.get("user_name", ""), "Email": w.get("user_email", ""),
                     "Customer ID": w.get("customer_id") or codes.get(str(w.get("user_id", "")), "") or "", "Amount": w.get("amount", 0), "Method": w.get("method", ""), "Payout Details": details,
                     "Status": (w.get("status") or "").capitalize(), "UTR / Ref": w.get("utr", ""), "Admin Note": w.get("admin_note", ""), "Updated (IST)": ist(w.get("updated_at"))})
    label = (f"{from_date or 'start'}_to_{to_date or 'today'}" if (from_date or to_date) else "all") + (f"_{status}" if status else "")
    fname = f"withdrawals_{label}"
    total_amt = round(sum(float(w.get("amount") or 0) for w in items), 2)
    hdrs = {"X-Row-Count": str(len(rows))}
    if format == "csv":
        import csv
        sio = io.StringIO()
        wr = csv.DictWriter(sio, fieldnames=cols)
        wr.writeheader(); wr.writerows(rows)
        return Response(content=("\ufeff" + sio.getvalue()).encode("utf-8"), media_type="text/csv", headers={**hdrs, "Content-Disposition": f"attachment; filename={fname}.csv"})
    if format == "excel":
        from xlsx_util import xlsx_bytes
        buf = xlsx_bytes(rows, cols, sheet="Withdrawals")
        return StreamingResponse(buf, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={**hdrs, "Content-Disposition": f"attachment; filename={fname}.xlsx"})
    if format == "pdf":
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.lib import colors
        from reportlab.lib.units import cm
        from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        buf = io.BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=landscape(A4), topMargin=1.2 * cm, leftMargin=1 * cm, rightMargin=1 * cm)
        styles = getSampleStyleSheet()
        counts = {s: sum(1 for w in items if w.get("status") == s) for s in ("pending", "approved", "paid", "rejected")}
        period = f"{from_date or 'Beginning'} → {to_date or 'Today'}" if (from_date or to_date) else "All time"
        elems = [Paragraph("RADHIKA TRADERS", ParagraphStyle("t", parent=styles["Title"], textColor=colors.HexColor("#991B1B"))),
                 Paragraph("Withdrawal Requests Report · Trusted Partner for Financial Growth", styles["Normal"]), Spacer(1, 6),
                 Paragraph(f"<b>Period:</b> {period} &nbsp;|&nbsp; <b>Status:</b> {(status or 'All').capitalize()}" + (f" &nbsp;|&nbsp; <b>Search:</b> {q}" if q else "") +
                           f" &nbsp;|&nbsp; <b>Requests:</b> {len(rows)} &nbsp;|&nbsp; <b>Total Amount:</b> Rs. {total_amt:g} &nbsp;|&nbsp; Pending {counts['pending']} · Approved {counts['approved']} · Paid {counts['paid']} · Rejected {counts['rejected']}", styles["Normal"]),
                 Paragraph(f"Generated {datetime.now(IST).strftime('%d-%m-%Y %H:%M')} IST by {admin.get('name', '')}", ParagraphStyle("s", parent=styles["Normal"], fontSize=7, textColor=colors.grey)), Spacer(1, 10)]
        pcols = ["Request ID", "Date (IST)", "Customer", "Email", "Amount", "Method", "Payout Details", "Status", "UTR / Ref"]
        cell = ParagraphStyle("c", parent=styles["Normal"], fontSize=7, leading=8.5)
        data = [pcols] + [[Paragraph(str(r[c]), cell) if c in ("Customer", "Email", "Payout Details") else (f"Rs.{r[c]}" if c == "Amount" else str(r[c])) for c in pcols] for r in rows]
        if len(data) == 1:
            data.append(["-", "No withdrawal requests match this filter", "", "", "", "", "", "", ""])
        table = Table(data, repeatRows=1, colWidths=[2.2 * cm, 2.6 * cm, 3.6 * cm, 4.6 * cm, 1.8 * cm, 1.8 * cm, 5.2 * cm, 1.8 * cm, 3.2 * cm])
        table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#991B1B")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("FONTSIZE", (0, 0), (-1, -1), 7),
                                   ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#E2E8F0")), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
        elems.append(table)
        doc.build(elems)
        buf.seek(0)
        return StreamingResponse(buf, media_type="application/pdf", headers={**hdrs, "Content-Disposition": f"attachment; filename={fname}.pdf"})
    raise HTTPException(status_code=400, detail="format must be csv, excel or pdf")


@api.get("/admin/withdrawals")
async def all_withdrawals(status: Optional[str] = None, page: int = 0, limit: int = 50, from_date: Optional[str] = None, to_date: Optional[str] = None, q: Optional[str] = None,
                          admin: dict = Depends(require_perm("withdrawals", "view"))):
    base, qry = _withdrawal_filter(status, from_date, to_date, q)
    paged = page > 0
    if paged:
        page, limit = _paged(page, limit)
        total = await db.withdrawals.count_documents(qry)
        items = await db.withdrawals.find(qry).sort("created_at", -1).skip((page - 1) * limit).limit(limit).to_list(limit)
        agg = await db.withdrawals.aggregate([{"$match": base}, {"$group": {"_id": "$status", "n": {"$sum": 1}, "amount": {"$sum": "$amount"}}}]).to_list(10)
        summary = {"total": sum(a["n"] for a in agg), "amount": round(sum(a["amount"] or 0 for a in agg), 2), **{s: 0 for s in ("pending", "approved", "paid", "rejected")}}
        for a in agg:
            summary[a["_id"]] = a["n"]
    else:
        items = await db.withdrawals.find(qry).sort("created_at", -1).to_list(5000)
    codes = {(w.get("payout_info") or {}).get("ifsc") for w in items if not (w.get("payout_info") or {}).get("bank_name") and (w.get("payout_info") or {}).get("ifsc")}
    found = {}
    for code in list(codes)[:100]:
        info = await lookup_ifsc_info(code)
        if info.get("available"):
            found[code] = (info.get("bank") or "", info.get("branch") or "")
    out = []
    for w in items:
        pi = dict(w.get("payout_info") or {})
        if not pi.get("bank_name") and pi.get("ifsc") in found:
            pi["bank_name"], pi["branch"] = found[pi["ifsc"]]
            await db.withdrawals.update_one({"_id": w["_id"]}, {"$set": {"payout_info.bank_name": pi["bank_name"], "payout_info.branch": pi["branch"]}})
        out.append({**{k: v for k, v in w.items() if k != "_id"}, "payout_info": pi, "id": str(w["_id"])})
    if paged:
        return {"items": out, "total": total, "page": page, "limit": limit, "pages": max(1, -(-total // limit)), "summary": summary}
    return out


@api.patch("/admin/withdrawals/{wid}")
async def update_withdrawal(wid: str, body: WithdrawStatusIn, request: Request, background: BackgroundTasks, admin: dict = Depends(require_perm("withdrawals", "edit"))):
    if body.status not in ("pending", "approved", "paid", "rejected"):
        raise HTTPException(status_code=400, detail="Invalid status")
    w = await db.withdrawals.find_one({"_id": ObjectId(wid)})
    if not w:
        raise HTTPException(status_code=404, detail="Not found")
    await db.withdrawals.update_one({"_id": ObjectId(wid)},
        {"$set": {"status": body.status, "admin_note": body.admin_note or "", "updated_at": now_iso(),
                  "proof_url": body.proof_url or w.get("proof_url", ""), "utr": body.utr or w.get("utr", ""),
                  **({"paid_at": now_iso()} if body.status == "paid" else {})}})
    if body.status == "paid":
        await db.transactions.insert_one({
            "user_id": w["user_id"], "amount": w["amount"], "type": "debit",
            "description": f"Withdrawal paid ({w['method']})", "ref_id": body.utr or f"WD-{wid[:8]}",
            "status": "completed", "campaign_id": None, "created_at": now_iso(),
        })
        base = f"{request.headers.get('x-forwarded-proto', request.url.scheme)}://{request.headers.get('x-forwarded-host', request.headers.get('host'))}"
        proof_link = f"{base}{body.proof_url}" if body.proof_url and body.proof_url.startswith("/") else (body.proof_url or "")
        background.add_task(send_payment_email, w.get("user_email", ""), w.get("user_name", ""), w["amount"], w["method"],
                            w.get("details", ""), body.utr or "", proof_link)
    await log_activity(admin, "withdrawal_status_updated", request, entity_type="withdrawal", entity_id=f"WD-{wid[:8]}", entity_label=w.get("user_name", ""),
                       client_id=w["user_id"], client_name=w.get("user_name", ""), status=body.status, amount=w["amount"],
                       detail=f"{w.get('status')} -> {body.status}" + (f" UTR {body.utr}" if body.utr else "") + (f" · {body.admin_note}" if body.admin_note else ""))
    if body.status != w.get("status"):
        msg = {"paid": f"₹{w['amount']:g} has been sent to your {w['method']}" + (f" · UTR {body.utr}" if body.utr else "") + ". Check your bank/UPI.",
               "approved": f"Your ₹{w['amount']:g} withdrawal is approved and will be paid shortly.",
               "rejected": f"Your ₹{w['amount']:g} withdrawal was rejected" + (f": {body.admin_note}" if body.admin_note else ". Amount returned to your wallet."),
               "pending": f"Your ₹{w['amount']:g} withdrawal is back under review."}[body.status]
        await push_service.notify_one({"user_id": w["user_id"], "title": {"paid": f"₹{w['amount']:g} Paid ✓", "approved": "Withdrawal Approved", "rejected": "Withdrawal Rejected", "pending": "Withdrawal Under Review"}[body.status],
                                       "body": msg, "link": "/app/withdrawals", "type": "withdrawal", "read": False, "created_at": now_iso()})
    return {"message": "Withdrawal updated"}


# ----------------------------- Banners -----------------------------
def banner_out(b: dict) -> dict:
    return {**{k: v for k, v in b.items() if k != "_id"}, "id": str(b["_id"])}


def _auto_banner(c: dict) -> dict:
    payout = c.get("payout_amount") or 0
    return {"id": f"auto-{c['_id']}", "auto": True, "title": (c.get("banner_headline") or "").strip() or c.get("offer_name", ""),
            "subtitle": (c.get("banner_tagline") or "").strip() or (f"Earn ₹{payout:g} per approved account" if payout else ""),
            "image_url": c.get("banner_url") or "", "logo_url": c.get("logo_url") or "", "company": c.get("company", ""),
            "campaign_type": c.get("campaign_type", ""), "payout_amount": payout, "payout_type": c.get("payout_type", ""),
            "investment": c.get("investment", ""), "requirement": c.get("min_requirement") or c.get("requirements", ""),
            "customer_benefit": c.get("customer_benefit", ""), "benefits": c.get("benefits", ""), "description": c.get("description", ""),
            "link": "", "campaign_id": str(c["_id"]), "enabled": c.get("show_in_slider", True) is not False, "order": c.get("slider_order", 0) or 0,
            "campaign_slug": c["slug"], "campaign_name": c.get("offer_name", ""), "campaign_live": True, "status": c.get("status"), "has_lead_form": any(f.get("enabled") for f in c.get("lead_fields", []))}


@api.get("/banners")
async def list_banners(all: bool = False, user: dict = Depends(get_current_user)):
    admin_all = all and user.get("role") in ("admin", "employee")
    q = {} if admin_all else {"enabled": True}
    items = await db.banners.find(q).sort([("order", 1), ("created_at", -1)]).to_list(100)
    out = []
    for b in items:
        o = banner_out(b)
        c = None
        if b.get("campaign_id") and ObjectId.is_valid(b["campaign_id"]):
            c = await db.campaigns.find_one({"_id": ObjectId(b["campaign_id"]), "is_deleted": False})
        elif (b.get("link") or "").startswith("/campaign/"):
            c = await db.campaigns.find_one({"slug": b["link"].split("/campaign/")[1].split("?")[0].strip("/"), "is_deleted": False})
        o["campaign_slug"] = c["slug"] if c else ""
        o["campaign_name"] = c["offer_name"] if c else ""
        o["campaign_live"] = bool(c and c.get("status") == "live" and c.get("offer_enabled", True))
        o["has_lead_form"] = bool(c and any(f.get("enabled") for f in c.get("lead_fields", [])))
        out.append(o)
    manual_ids = {b.get("campaign_id") for b in items if b.get("campaign_id")}
    cq = {"is_deleted": False, "status": "live", "offer_enabled": True}
    if not admin_all:
        cq["show_in_slider"] = {"$ne": False}
    camps = await db.campaigns.find(cq).sort([("slider_order", 1), ("created_at", -1)]).to_list(50)
    autos = [_auto_banner(c) for c in camps if str(c["_id"]) not in manual_ids]
    if admin_all:
        return {"manual": out, "auto": autos}
    return out + autos


@api.post("/admin/banners")
async def create_banner(body: BannerIn, request: Request, admin: dict = Depends(require_perm("campaigns", "edit"))):
    doc = {**body.model_dump(), "created_at": now_iso()}
    res = await db.banners.insert_one(doc)
    await log_activity(admin, "banner_created", request, entity_type="banner", entity_id=str(res.inserted_id), entity_label=body.title, campaign_id=body.campaign_id or "", status="created")
    return banner_out(await db.banners.find_one({"_id": res.inserted_id}))


@api.put("/admin/banners/{bid}")
async def update_banner(bid: str, body: BannerIn, request: Request, admin: dict = Depends(require_perm("campaigns", "edit"))):
    await db.banners.update_one({"_id": ObjectId(bid)}, {"$set": body.model_dump()})
    b = await db.banners.find_one({"_id": ObjectId(bid)})
    if not b:
        raise HTTPException(status_code=404, detail="Banner not found")
    await log_activity(admin, "banner_updated", request, entity_type="banner", entity_id=bid, entity_label=body.title, campaign_id=body.campaign_id or "", status="updated")
    return banner_out(b)


@api.delete("/admin/banners/{bid}")
async def delete_banner(bid: str, request: Request, admin: dict = Depends(require_perm("campaigns", "edit"))):
    await db.banners.delete_one({"_id": ObjectId(bid)})
    await log_activity(admin, "banner_deleted", request, entity_type="banner", entity_id=bid, status="deleted")
    return {"message": "Banner deleted"}


# ----------------------------- Security: transaction password, change password, recover email -----------------------------
class ChangePasswordIn(BaseModel):
    current_password: str
    new_password: str


class TxnPasswordIn(BaseModel):
    login_password: Optional[str] = ""
    otp: Optional[str] = ""
    new_password: str


class RecoverEmailIn(BaseModel):
    mobile: str
    pan: Optional[str] = ""
    dob: Optional[str] = ""


async def _log_security(user_id: Optional[str], event: str, request: Request, detail: str = ""):
    await db.security_logs.insert_one({"user_id": user_id, "event": event, "detail": detail,
                                       "ip": request.headers.get("x-forwarded-for", request.client.host if request.client else ""),
                                       "created_at": now_iso()})


async def _issue_otp(email: str, name: str, purpose: str):
    code = generate_otp()
    await db.otp_codes.delete_many({"email": email, "purpose": purpose})
    await db.otp_codes.insert_one({"email": email, "code": code, "purpose": purpose, "attempts": 0,
                                   "expires_at": (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat(),
                                   "used": False, "created_at": now_iso()})
    logger.info(f"[OTP {purpose}] {email} -> {code}")
    await send_otp_email(email, name, code, "reset")


async def _consume_otp(email: str, purpose: str, code: str):
    rec = await db.otp_codes.find_one({"email": email, "purpose": purpose, "used": False})
    if not rec or rec.get("attempts", 0) >= 5:
        raise HTTPException(status_code=400, detail="Invalid or expired OTP. Please request a new one.")
    if rec["code"] != code:
        await db.otp_codes.update_one({"_id": rec["_id"]}, {"$inc": {"attempts": 1}})
        raise HTTPException(status_code=400, detail="Invalid OTP code")
    if rec["expires_at"] < now_iso():
        raise HTTPException(status_code=400, detail="OTP expired. Please request a new one.")
    await db.otp_codes.update_one({"_id": rec["_id"]}, {"$set": {"used": True}})


@api.post("/security/change-password")
async def change_password(body: ChangePasswordIn, request: Request, user: dict = Depends(get_current_user)):
    full = await db.users.find_one({"_id": ObjectId(user["id"])})
    if not verify_password(body.current_password, full.get("password_hash", "")):
        await _log_security(user["id"], "login_password_change_failed", request)
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    if len(body.new_password) < 8:
        raise HTTPException(status_code=400, detail="New password must be at least 8 characters")
    await db.users.update_one({"_id": full["_id"]}, {"$set": {"password_hash": hash_password(body.new_password)}})
    await _log_security(user["id"], "login_password_changed", request)
    return {"message": "Login password changed"}


@api.post("/security/transaction-password/otp")
async def txn_password_otp(request: Request, user: dict = Depends(get_current_user)):
    full = await db.users.find_one({"_id": ObjectId(user["id"])})
    await _issue_otp(full["email"], full.get("name", ""), "txn")
    return {"message": "OTP sent to your registered email"}


@api.post("/security/transaction-password")
async def set_txn_password(body: TxnPasswordIn, request: Request, user: dict = Depends(get_current_user)):
    full = await db.users.find_one({"_id": ObjectId(user["id"])})
    if not re.fullmatch(r"\d{4,6}", body.new_password):
        raise HTTPException(status_code=400, detail="Transaction password must be a 4–6 digit PIN")
    if verify_password(body.new_password, full.get("password_hash", "")):
        raise HTTPException(status_code=400, detail="Transaction password must be different from login password")
    if full.get("txn_password_hash"):
        if not body.otp:
            raise HTTPException(status_code=400, detail="OTP is required to reset transaction password")
        await _consume_otp(full["email"], "txn", body.otp)
        event = "transaction_password_reset"
    else:
        if not body.login_password or not verify_password(body.login_password, full.get("password_hash", "")):
            raise HTTPException(status_code=400, detail="Login password is incorrect")
        event = "transaction_password_set"
    await db.users.update_one({"_id": full["_id"]}, {"$set": {"txn_password_hash": hash_password(body.new_password), "txn_failed": 0}})
    await _log_security(user["id"], event, request)
    return {"message": "Transaction password saved", "has_txn_password": True}


async def require_txn_password(user_id: str, pin: str, request: Request):
    full = await db.users.find_one({"_id": ObjectId(user_id)})
    if not full.get("txn_password_hash"):
        raise HTTPException(status_code=400, detail="Please set your Transaction Password in Profile → Security first")
    if full.get("txn_failed", 0) >= 5 and (full.get("txn_locked_until") or "") > now_iso():
        raise HTTPException(status_code=429, detail="Too many wrong attempts. Try again after 30 minutes.")
    if not pin or not verify_password(pin, full["txn_password_hash"]):
        upd = {"$inc": {"txn_failed": 1}}
        if full.get("txn_failed", 0) + 1 >= 5:
            upd["$set"] = {"txn_locked_until": (datetime.now(timezone.utc) + timedelta(minutes=30)).isoformat()}
        await db.users.update_one({"_id": full["_id"]}, upd)
        await _log_security(user_id, "transaction_password_failed", request)
        raise HTTPException(status_code=400, detail="Incorrect transaction password")
    await db.users.update_one({"_id": full["_id"]}, {"$set": {"txn_failed": 0}})


@api.post("/auth/recover-email")
async def recover_email(body: RecoverEmailIn, request: Request):
    mobile = re.sub(r"\D", "", body.mobile)[-10:]
    if len(mobile) != 10:
        raise HTTPException(status_code=400, detail="Enter a valid 10-digit mobile number")
    hour_ago = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    tries = await db.security_logs.count_documents({"event": "email_recovery_attempt", "detail": mobile, "created_at": {"$gte": hour_ago}})
    if tries >= 5:
        raise HTTPException(status_code=429, detail="Too many attempts. Please try again after 1 hour.")
    await _log_security(None, "email_recovery_attempt", request, mobile)
    user = await db.users.find_one({"mobile": {"$regex": f"{mobile}$"}, "role": "customer"})
    ok = False
    if user:
        pan_ok = body.pan and user.get("kyc", {}).get("pan", "").upper() == body.pan.strip().upper()
        dob_ok = body.dob and user.get("dob") and user["dob"] == body.dob
        ok = bool(pan_ok or dob_ok)
    if not ok:
        raise HTTPException(status_code=400, detail="Details do not match our records")
    em = user["email"]
    local, domain = em.split("@", 1)
    masked = local[0] + "*" * max(3, len(local) - 2) + local[-1] + "@" + domain if len(local) > 2 else local[0] + "***@" + domain
    await _log_security(str(user["_id"]), "email_recovered", request, mobile)
    return {"masked_email": masked}


@api.get("/security/status")
async def security_status(user: dict = Depends(get_current_user)):
    full = await db.users.find_one({"_id": ObjectId(user["id"])})
    logs = await db.security_logs.find({"user_id": user["id"]}).sort("created_at", -1).to_list(10)
    out = {"has_txn_password": bool(full.get("txn_password_hash")),
           "logs": [{"event": l["event"], "created_at": l["created_at"], "detail": l.get("detail", ""), "ip": l.get("ip", "")} for l in logs]}
    if full.get("role") == "admin":
        devs = await db.admin_devices.find({"user_id": user["id"]}, {"_id": 0, "user_agent": 0}).sort("last_seen", -1).to_list(50)
        out["devices"] = devs
    return out


# ----------------------------- Notifications, KYC mgmt, Broadcast -----------------------------
class KycStatusIn(BaseModel):
    status: str
    note: Optional[str] = ""


class BroadcastIn(BaseModel):
    subject: str
    message: str
    audience: str = "all"          # all | selected
    user_ids: List[str] = []
    campaign_id: Optional[str] = ""
    channels: List[str] = ["email", "in_app"]


class AdminNotifyIn(BaseModel):
    title: str
    body: str = ""
    link: str = ""


def notif_out(n: dict) -> dict:
    return {**{k: v for k, v in n.items() if k != "_id"}, "id": str(n["_id"])}


@api.get("/notifications")
async def list_notifications(user: dict = Depends(get_current_user)):
    items = await db.notifications.find({"user_id": user["id"]}).sort("created_at", -1).to_list(50)
    unread = await db.notifications.count_documents({"user_id": user["id"], "read": False})
    return {"unread": unread, "items": [notif_out(n) for n in items]}


class PushSubIn(BaseModel):
    subscription: dict
    device: Optional[str] = ""


class PushUnsubIn(BaseModel):
    endpoint: str


@api.get("/push/vapid-public-key")
async def push_vapid_key():
    return {"key": push_service.VAPID_PUBLIC_KEY}


@api.post("/push/subscribe")
async def push_subscribe(body: PushSubIn, user: dict = Depends(get_current_user)):
    if not body.subscription.get("endpoint") or not body.subscription.get("keys"):
        raise HTTPException(status_code=400, detail="Invalid push subscription")
    await push_service.save_subscription(user["id"], user["role"], body.subscription, body.device or "")
    return {"message": "Push alerts enabled", "devices": await push_service.count_for(user["id"])}


@api.post("/push/unsubscribe")
async def push_unsubscribe(body: PushUnsubIn, user: dict = Depends(get_current_user)):
    await push_service.remove_subscription(user["id"], body.endpoint)
    return {"message": "Push alerts disabled", "devices": await push_service.count_for(user["id"])}


class PushPrefsIn(BaseModel):
    sound: str


@api.get("/push/prefs")
async def push_prefs(user: dict = Depends(get_current_user)):
    u = await db.users.find_one({"_id": ObjectId(user["id"])}, {"push_sound": 1})
    return {"sound": (u or {}).get("push_sound") or "alert"}


@api.put("/push/prefs")
async def push_prefs_save(body: PushPrefsIn, user: dict = Depends(get_current_user)):
    if body.sound not in ("alert", "chime", "bell", "pop"):
        raise HTTPException(status_code=400, detail="Unknown sound")
    await db.users.update_one({"_id": ObjectId(user["id"])}, {"$set": {"push_sound": body.sound}})
    return {"sound": body.sound}


@api.post("/push/test")
async def push_test(user: dict = Depends(get_current_user)):
    r = await push_service.send_push([user["id"]], "Radhika Traders — Test alert", f"Hi {user.get('name', '')}, push alerts are working on this device.", "/", tag="test", kind="test")
    if not r.get("devices"):
        raise HTTPException(status_code=400, detail="No device subscribed. Turn on alerts first.")
    return r


@api.post("/notifications/read")
async def mark_notifications_read(ids: List[str] = [], user: dict = Depends(get_current_user)):
    q = {"user_id": user["id"]}
    if ids:
        q["_id"] = {"$in": [ObjectId(i) for i in ids if ObjectId.is_valid(i)]}
    await db.notifications.update_many(q, {"$set": {"read": True}})
    return {"message": "ok"}


@api.get("/admin/kyc/search")
async def admin_search_kyc(q: str, admin: dict = Depends(require_perm("clients", "view"))):
    term = (q or "").strip()
    if len(term) < 3:
        raise HTTPException(status_code=400, detail="Enter at least 3 characters (PAN, Aadhaar, Client/Referral ID, mobile, email or name)")
    rx = {"$regex": re.escape(term), "$options": "i"}
    ors = [{"kyc.pan": term.upper()}, {"kyc.aadhaar": re.sub(r"\s", "", term)}, {"referral_code": term.upper()}, {"mobile": rx}, {"email": rx}, {"name": rx},
           {"bank.bank_account": re.sub(r"\s", "", term)}, {"bank.upi": rx}]
    if ObjectId.is_valid(term):
        ors.append({"_id": ObjectId(term)})
    users = await db.users.find({"role": "customer", "$or": ors}).limit(25).to_list(25)
    out = []
    for u in users:
        pu = public_user(u)
        pu["kyc"] = {**u.get("kyc", {}), "status": u.get("kyc", {}).get("status", "not_submitted")}
        pu["bank"] = u.get("bank", {})
        out.append(pu)
    return {"query": term, "count": len(out), "results": out}


@api.get("/admin/kyc")
async def admin_list_kyc(status: Optional[str] = None, page: int = 1, limit: int = 25, admin: dict = Depends(require_perm("clients", "view"))):
    base = {"role": "customer", "email_verified": True}
    q = {**base, "kyc.status": status} if status else {**base, "kyc.status": {"$ne": "not_submitted"}}
    page, limit = _paged(page, limit)
    total, users, counts = await asyncio.gather(
        db.users.count_documents(q),
        db.users.find(q).sort("kyc.submitted_at", -1).skip((page - 1) * limit).limit(limit).to_list(limit),
        db.users.aggregate([{"$match": {**base, "kyc.status": {"$in": ["pending", "verified", "rejected", "deactivated"]}}}, {"$group": {"_id": "$kyc.status", "n": {"$sum": 1}}}]).to_list(10),
    )
    out = []
    for u in users:
        pu = public_user(u)
        pu["kyc"] = {**u.get("kyc", {}), "status": u.get("kyc", {}).get("status", "not_submitted")}
        pu["bank"] = u.get("bank", {})
        out.append(pu)
    return {"items": out, "page": page, "pages": max(1, -(-total // limit)), "total": total, "limit": limit, "counts": {c["_id"]: c["n"] for c in counts}}


@api.patch("/admin/kyc/{uid}")
async def admin_update_kyc(uid: str, body: KycStatusIn, request: Request, admin: dict = Depends(require_perm("clients", "edit"))):
    if body.status not in ("pending", "verified", "rejected", "deactivated"):
        raise HTTPException(status_code=400, detail="Invalid KYC status")
    u = await db.users.find_one({"_id": ObjectId(uid), "role": "customer"})
    if not u:
        raise HTTPException(status_code=404, detail="Customer not found")
    await db.users.update_one({"_id": u["_id"]}, {"$set": {"kyc.status": body.status, "kyc.admin_note": body.note or "",
                                                            "kyc.reviewed_at": now_iso(), "kyc.reviewed_by": admin["email"]}})
    msg = {"verified": "Your KYC has been verified. Withdrawals are now enabled.",
           "rejected": f"Your KYC was rejected. {body.note or 'Please re-submit correct details.'}",
           "deactivated": f"Your KYC has been deactivated. {body.note or 'Contact support.'}",
           "pending": "Your KYC is under review."}[body.status]
    await push_service.notify_one({"user_id": uid, "title": f"KYC {body.status.capitalize()}", "body": msg, "link": "/app/profile",
                                       "type": "kyc", "read": False, "created_at": now_iso()})
    await log_activity(admin, "kyc_status_updated", request, entity_type="kyc", entity_id=u.get("referral_code", uid), entity_label=u.get("name", ""),
                       client_id=uid, client_name=u.get("name", ""), status=body.status, detail=body.note or "")
    return {"message": "KYC updated", "status": body.status}


@api.post("/admin/broadcast")
async def admin_broadcast(body: BroadcastIn, request: Request, background: BackgroundTasks, admin: dict = Depends(require_perm("reports", "edit"))):
    if not body.subject.strip() or not body.message.strip():
        raise HTTPException(status_code=400, detail="Subject and message are required")
    q = {"role": "customer", "email_verified": True}
    if body.audience == "selected":
        if not body.user_ids:
            raise HTTPException(status_code=400, detail="Select at least one customer")
        q["_id"] = {"$in": [ObjectId(i) for i in body.user_ids if ObjectId.is_valid(i)]}
    users = await db.users.find(q, {"email": 1, "name": 1, "referral_code": 1}).to_list(10000)
    push_reach = len(await db.push_subscriptions.distinct("user_id", {"user_id": {"$in": [str(u["_id"]) for u in users]}})) if "in_app" in body.channels else 0
    c = await db.campaigns.find_one({"_id": ObjectId(body.campaign_id)}) if body.campaign_id and ObjectId.is_valid(body.campaign_id) else None
    link = f"/campaign/{c['slug']}" if c else ""
    res = await db.broadcasts.insert_one({"kind": "manual", "subject": body.subject, "message": body.message, "audience": body.audience,
                                          "campaign_id": body.campaign_id or "", "channels": body.channels, "recipients": len(users), "push_reach": push_reach,
                                          "sent": 0, "failed": 0, "status": "sending", "created_by": admin["email"], "created_at": now_iso()})
    background.add_task(run_broadcast, res.inserted_id, users, body, c, link, _origin(request))
    await log_activity(admin, "broadcast_sent", request, entity_type="broadcast", entity_id=str(res.inserted_id), entity_label=body.subject[:80],
                       campaign_id=body.campaign_id or "", campaign_name=c["offer_name"] if c else "", status="sending", amount=len(users), detail=f"{body.audience} · {','.join(body.channels)}")
    return {"message": f"Sending to {len(users)} customers" + (f" · phone alert to {push_reach}" if "in_app" in body.channels else ""), "id": str(res.inserted_id), "recipients": len(users), "push_reach": push_reach}


@api.get("/admin/push/reach")
async def admin_push_reach(admin: dict = Depends(require_perm("reports", "view"))):
    ids = [str(u["_id"]) async for u in db.users.find({"role": "customer", "email_verified": True}, {"_id": 1})]
    with_push = await db.push_subscriptions.distinct("user_id", {"user_id": {"$in": ids}})
    return {"customers": len(ids), "with_push": len(with_push), "devices": await db.push_subscriptions.count_documents({"user_id": {"$in": ids}})}


async def run_broadcast(bid, users: list, body: BroadcastIn, c: dict | None, link: str, origin: str):
    if "in_app" in body.channels and users:
        await push_service.notify_many([{"user_id": str(u["_id"]), "title": body.subject, "body": body.message[:300], "link": link,
                                             "type": "broadcast", "read": False, "created_at": now_iso()} for u in users])
    sent = failed = 0
    if "email" in body.channels:
        for u in users:
            personal = f"{origin}/api/go/{c['slug']}?ref={u['referral_code']}" if (c and u.get("referral_code")) else (f"{origin}{link}" if link else "")
            ok = await send_broadcast_email(u.get("email", ""), u.get("name", ""), body.subject, body.message, c, personal)
            sent, failed = (sent + 1, failed) if ok else (sent, failed + 1)
    await db.broadcasts.update_one({"_id": bid}, {"$set": {"sent": sent, "failed": failed, "status": "done", "finished_at": now_iso()}})


@api.get("/admin/broadcasts")
async def admin_broadcasts(admin: dict = Depends(require_perm("reports", "view"))):
    items = await db.broadcasts.find().sort("created_at", -1).to_list(200)
    return [notif_out(b) for b in items]


@api.get("/admin/notifications")
async def admin_notifications(admin: dict = Depends(require_admin)):
    pipeline = [{"$group": {"_id": {"title": "$title", "created_at": {"$substr": ["$created_at", 0, 16]}, "type": "$type", "link": "$link"},
                            "count": {"$sum": 1}, "read": {"$sum": {"$cond": ["$read", 1, 0]}}}},
                {"$sort": {"_id.created_at": -1}}, {"$limit": 100}]
    rows = await db.notifications.aggregate(pipeline).to_list(100)
    return [{"title": r["_id"]["title"], "type": r["_id"]["type"], "link": r["_id"].get("link", ""), "created_at": r["_id"]["created_at"],
             "recipients": r["count"], "read": r["read"]} for r in rows]


@api.delete("/admin/notifications")
async def admin_delete_notifications(title: str = Query(...), created_at: str = Query(...), admin: dict = Depends(require_admin)):
    r = await db.notifications.delete_many({"title": title, "created_at": {"$regex": f"^{re.escape(created_at)}"}})
    return {"deleted": r.deleted_count}


# ----------------------------- Admin: customers & credit -----------------------------
@api.get("/admin/customers")
async def list_customers(include_deleted: bool = False, search: Optional[str] = None, page: int = 0, limit: int = 50, admin: dict = Depends(require_perm("clients", "view"))):
    q = {"role": "customer", "email_verified": True}
    if not include_deleted:
        q["account_status"] = {"$ne": "deleted"}
    if search:
        rx = {"$regex": re.escape(search.strip()), "$options": "i"}
        q["$or"] = [{"name": rx}, {"email": rx}, {"mobile": rx}, {"referral_code": rx}]
    paged = page > 0
    if paged:
        page, limit = _paged(page, limit)
        total = await db.users.count_documents(q)
        users = await db.users.find(q).sort("created_at", -1).skip((page - 1) * limit).limit(limit).to_list(limit)
    else:
        users = await db.users.find(q).sort("created_at", -1).to_list(5000)
    out = await _customers_with_wallet(users)
    if paged:
        return {"items": out, "total": total, "page": page, "limit": limit, "pages": max(1, -(-total // limit))}
    return out


async def _customers_with_wallet(users: list) -> list:
    ids = [str(u["_id"]) for u in users]
    agg = {i: {"credit": 0.0, "debit": 0.0, "adjust": 0.0, "paid": 0.0, "pending": 0.0} for i in ids}
    txn_rows = await db.transactions.aggregate([
        {"$match": {"user_id": {"$in": ids}, "type": {"$in": ["credit", "debit"]}}},
        {"$group": {"_id": {"u": "$user_id", "t": "$type"}, "total": {"$sum": "$amount"}}},
    ]).to_list(None)
    for r in txn_rows:
        a = agg.get(r["_id"]["u"])
        if a:
            a[r["_id"]["t"]] += float(r["total"] or 0)
    for r in await db.transactions.aggregate([{"$match": {"user_id": {"$in": ids}, "type": "debit", "source": {"$exists": True, "$ne": None}}},
                                               {"$group": {"_id": "$user_id", "total": {"$sum": "$amount"}}}]).to_list(None):
        if r["_id"] in agg:
            agg[r["_id"]]["adjust"] += float(r["total"] or 0)
    wd_rows = await db.withdrawals.aggregate([
        {"$match": {"user_id": {"$in": ids}, "status": {"$in": ["paid", "pending", "approved"]}}},
        {"$group": {"_id": {"u": "$user_id", "s": "$status"}, "total": {"$sum": "$amount"}}},
    ]).to_list(None)
    for r in wd_rows:
        a = agg.get(r["_id"]["u"])
        if not a:
            continue
        key = "paid" if r["_id"]["s"] == "paid" else "pending"
        a[key] += float(r["total"] or 0)
    out = []
    for u in users:
        a = agg[str(u["_id"])]
        pu = public_user(u)
        pu["wallet"] = {
            "balance": round(a["credit"] - a["debit"] - a["pending"], 2),
            "total_earnings": round(a["credit"] - a["adjust"], 2),
            "total_credited": round(a["credit"], 2),
            "total_withdrawn": round(a["paid"], 2),
            "pending_withdrawal": round(a["pending"], 2),
        }
        out.append(pu)
    return out


def _export_bounds(period: str, month: Optional[str], year: Optional[int], date_from: Optional[str], date_to: Optional[str]):
    today = datetime.now(IST).date()
    if period == "today":
        s, e = today, today
    elif period == "yesterday":
        s = e = today - timedelta(days=1)
    elif period == "month":
        try:
            y, m = (int(x) for x in (month or "").split("-"))
            s = datetime(y, m, 1).date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Select a month")
        e = (datetime(y + (m == 12), (m % 12) + 1, 1) - timedelta(days=1)).date()
    elif period == "year":
        if not year:
            raise HTTPException(status_code=400, detail="Select a year")
        s, e = datetime(year, 1, 1).date(), datetime(year, 12, 31).date()
    elif period == "custom":
        try:
            s, e = datetime.fromisoformat(date_from or "").date(), datetime.fromisoformat(date_to or "").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Select both From and To dates")
        if s > e:
            raise HTTPException(status_code=400, detail="From date must be before To date")
    else:
        raise HTTPException(status_code=400, detail="Invalid period")
    start = datetime.combine(s, datetime.min.time(), tzinfo=IST)
    end = datetime.combine(e + timedelta(days=1), datetime.min.time(), tzinfo=IST)
    return start, end, f"{s.isoformat()}_to_{e.isoformat()}" if s != e else s.isoformat()


@api.get("/admin/customers/export")
async def export_customers(request: Request, period: str = "today", format: str = "excel", month: Optional[str] = None, year: Optional[int] = None,
                           date_from: Optional[str] = None, date_to: Optional[str] = None, include_deleted: bool = False,
                           admin: dict = Depends(require_perm("clients", "view"))):
    start, end, label = _export_bounds(period, month, year, date_from, date_to)
    q = {"role": "customer", "email_verified": True, "created_at": {"$gte": start.astimezone(timezone.utc).isoformat(), "$lt": end.astimezone(timezone.utc).isoformat()}}
    if not include_deleted:
        q["account_status"] = {"$ne": "deleted"}
    users = await db.users.find(q).sort("created_at", 1).to_list(20000)
    items = await _customers_with_wallet(users)
    cols = ["Sr No", "Name", "Mobile", "Email", "Referral Code", "Referred By", "Registered On (IST)", "KYC Status", "Account Status", "Wallet Balance", "Total Earnings", "Total Withdrawn", "Pending Withdrawal", "Customer ID"]
    rows = []
    for i, (u, pu) in enumerate(zip(users, items), 1):
        try:
            reg = datetime.fromisoformat(u.get("created_at", "")).astimezone(IST).strftime("%d-%m-%Y %I:%M %p")
        except ValueError:
            reg = u.get("created_at", "")
        rows.append({"Sr No": i, "Name": pu.get("name", ""), "Mobile": pu.get("mobile", ""), "Email": pu.get("email", ""), "Referral Code": pu.get("referral_code", ""),
                     "Referred By": u.get("referred_by_code") or "", "Registered On (IST)": reg, "KYC Status": ((pu.get("kyc") or {}).get("status") or "not_submitted").replace("_", " ").title(),
                     "Account Status": (pu.get("account_status") or "active").title(), "Wallet Balance": pu["wallet"]["balance"], "Total Earnings": pu["wallet"]["total_earnings"],
                     "Total Withdrawn": pu["wallet"]["total_withdrawn"], "Pending Withdrawal": pu["wallet"]["pending_withdrawal"], "Customer ID": pu.get("id", "")})
    await log_activity(admin, "customers_export", request, entity_type="customer", status="exported", detail=f"{period} {label} · {len(rows)} rows · {format}")
    fname = f"customers_{period}_{label}"
    hdrs = {"X-Row-Count": str(len(rows)), "Access-Control-Expose-Headers": "X-Row-Count, Content-Disposition"}
    if format == "csv":
        import csv
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
        return Response(content="\ufeff" + buf.getvalue(), media_type="text/csv; charset=utf-8", headers={**hdrs, "Content-Disposition": f"attachment; filename={fname}.csv"})
    buf = xlsx_bytes(rows, cols, "Customers", max_width=40)
    return StreamingResponse(buf, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={**hdrs, "Content-Disposition": f"attachment; filename={fname}.xlsx"})


class AccountStatusIn(BaseModel):
    status: str  # active | deactivated | disabled | deleted | purge
    reason: str = ""


PLAY_REVIEWER_EMAIL = "playstore.reviewer@radhikatraders.net"


@api.get("/admin/play-reviewer")
async def play_reviewer_status(admin: dict = Depends(require_admin)):
    u = await db.users.find_one({"email": PLAY_REVIEWER_EMAIL}, {"created_at": 1, "play_reviewer_reset_at": 1, "referral_code": 1})
    return {"email": PLAY_REVIEWER_EMAIL, "exists": bool(u), "created_at": u.get("created_at") if u else None, "reset_at": u.get("play_reviewer_reset_at") if u else None, "referral_code": u.get("referral_code") if u else None}


@api.post("/admin/play-reviewer")
async def play_reviewer_reset(request: Request, admin: dict = Depends(require_admin)):
    """Create (or reset the password of) the demo customer login that Google Play reviewers use. Demo account: no KYC, no payouts."""
    password = "Review@" + secrets.token_urlsafe(9)
    base = {"name": "Google Play Reviewer", "mobile": "9000000001", "address": "Demo account for app review", "role": "customer", "email_verified": True,
            "account_status": "active", "is_demo": True, "play_reviewer_reset_at": now_iso(), "password_hash": await asyncio.to_thread(hash_password, password)}
    existing = await db.users.find_one({"email": PLAY_REVIEWER_EMAIL}, {"_id": 1})
    if existing:
        await db.users.update_one({"_id": existing["_id"]}, {"$set": base})
    else:
        await db.users.insert_one({**base, "email": PLAY_REVIEWER_EMAIL, "referral_code": generate_referral_code(), "kyc": {"status": "not_submitted"}, "bank": {},
                                   "referred_by_code": "", "referral_bonus_paid": True, "terms_accepted": {"version": "demo", "accepted_at": now_iso()}, "created_at": now_iso()})
    await _log_security(admin["id"], "play_reviewer_reset", request, PLAY_REVIEWER_EMAIL)
    return {"email": PLAY_REVIEWER_EMAIL, "password": password}


@api.patch("/admin/customers/{uid}/status")
async def admin_set_account_status(uid: str, body: AccountStatusIn, request: Request, admin: dict = Depends(require_perm("clients", "edit"))):
    if body.status not in ("active", "deactivated", "disabled", "deleted", "purge"):
        raise HTTPException(status_code=400, detail="Invalid status")
    if not ObjectId.is_valid(uid):
        raise HTTPException(status_code=404, detail="Customer not found")
    u = await db.users.find_one({"_id": ObjectId(uid), "role": "customer"})
    if not u:
        raise HTTPException(status_code=404, detail="Customer not found")
    reason = (body.reason or "").strip()[:300]
    if body.status != "active" and not reason:
        raise HTTPException(status_code=400, detail="Please write a reason")
    if body.status == "purge":
        await db.users.delete_one({"_id": u["_id"]})
        await db.transactions.delete_many({"user_id": uid})
        await db.withdrawals.delete_many({"user_id": uid})
        await db.notifications.delete_many({"user_id": uid})
        await db.leads.update_many({"partner_id": uid}, {"$set": {"partner_deleted": True}})
        await _log_security(admin["id"], "customer_purged", request, f"{u.get('email')} — {reason}")
        await log_activity(admin, "customer_purged", request, entity_type="customer", entity_id=u.get("referral_code", uid), entity_label=u.get("name", ""), client_id=uid, client_name=u.get("name", ""), status="purged", detail=reason)
        return {"message": f"{u.get('name')} permanently deleted"}
    upd = {"account_status": body.status, "account_status_reason": "" if body.status == "active" else reason,
           "account_status_at": now_iso(), "account_status_by": admin["id"]}
    await db.users.update_one({"_id": u["_id"]}, {"$set": upd, "$push": {"account_status_history": {"status": body.status, "reason": reason, "at": now_iso(), "by": admin.get("email")}}})
    await _log_security(admin["id"], f"customer_{body.status}", request, f"{u.get('email')} — {reason}")
    await log_activity(admin, "customer_status_changed", request, entity_type="customer", entity_id=u.get("referral_code", uid), entity_label=u.get("name", ""), client_id=uid, client_name=u.get("name", ""), status=body.status, detail=reason)
    if body.status != u.get("account_status", "active"):
        title, msg = {"active": ("Account Activated ✓", "Your Radhika Traders account is active again. You can share links and withdraw as usual."),
                      "deactivated": ("Account Paused", f"Your account has been temporarily paused. Reason: {reason}. Contact support to resume."),
                      "disabled": ("Account Disabled", f"Your account has been disabled. Reason: {reason}. Contact support for help."),
                      "deleted": ("Account Closed", f"Your account has been closed. Reason: {reason}.")}[body.status]
        await push_service.notify_one({"user_id": uid, "title": title, "body": msg, "link": "/app/dashboard", "type": "account", "read": False, "created_at": now_iso()})
    return {"message": f"{u.get('name')} is now {'paused' if body.status == 'deactivated' else body.status}", "account_status": body.status}



@api.post("/admin/credit")
async def credit_wallet(body: CreditIn, request: Request, admin: dict = Depends(require_perm("payments", "edit"))):
    u = await db.users.find_one({"_id": ObjectId(body.user_id)})
    if not u:
        raise HTTPException(status_code=404, detail="Customer not found")
    doc = {
        "user_id": body.user_id, "amount": abs(body.amount), "type": "credit",
        "description": body.description, "ref_id": body.ref_id or f"CR-{uuid.uuid4().hex[:8].upper()}",
        "campaign_id": body.campaign_id, "status": "completed", "created_by": admin.get("username") or admin.get("email"), "created_at": now_iso(),
    }
    await db.transactions.insert_one(doc)
    await log_activity(admin, "wallet_credited", request, entity_type="wallet", entity_id=doc["ref_id"], entity_label=u.get("name", ""), client_id=body.user_id,
                       client_name=u.get("name", ""), campaign_id=body.campaign_id or "", status="credited", amount=abs(body.amount), detail=body.description)
    await push_service.notify_one({"user_id": body.user_id, "title": f"₹{abs(body.amount):g} credited to your wallet", "body": f"{body.description} · Ref {doc['ref_id']}",
                                   "link": "/app/wallet", "type": "wallet", "read": False, "created_at": now_iso()})
    return {"message": "Wallet credited"}


@api.post("/admin/wallet/adjust")
async def admin_adjust_wallet(body: WalletAdjustIn, request: Request, admin: dict = Depends(require_perm("payments", "edit"))):
    if body.mode not in ("add", "deduct", "zero"):
        raise HTTPException(status_code=400, detail="Invalid mode")
    reason = (body.reason or "").strip()
    if not reason:
        raise HTTPException(status_code=400, detail="Please write a reason for this adjustment")
    u = await db.users.find_one({"_id": ObjectId(body.user_id), "role": "customer"}) if ObjectId.is_valid(body.user_id) else None
    if not u or u.get("account_status") == "deleted":
        raise HTTPException(status_code=404, detail="Customer not found")
    before = await compute_wallet(body.user_id)
    if body.mode == "zero":
        amount = round(before["balance"], 2)
        if amount <= 0:
            raise HTTPException(status_code=400, detail="Wallet balance is already ₹0")
        ttype = "debit"
    else:
        amount = round(float(body.amount), 2)
        if amount <= 0:
            raise HTTPException(status_code=400, detail="Amount must be greater than 0")
        ttype = "credit" if body.mode == "add" else "debit"
        if ttype == "debit" and amount > before["balance"] + 0.001:
            raise HTTPException(status_code=400, detail=f"Cannot deduct ₹{amount:g} — available balance is only ₹{before['balance']:g}")
    ref_id = f"ADJ-{uuid.uuid4().hex[:8].upper()}"
    label = {"add": "Wallet adjustment (added)", "deduct": "Wallet adjustment (deducted)", "zero": "Wallet reset to ₹0"}[body.mode]
    await db.transactions.insert_one({"user_id": body.user_id, "amount": amount, "type": ttype, "description": f"{label} · {reason}", "ref_id": ref_id,
                                      "campaign_id": None, "status": "completed", "source": "admin_adjust", "mode": body.mode,
                                      "created_by": admin["email"], "created_at": now_iso()})
    after = await compute_wallet(body.user_id)
    await db.wallet_adjustments.insert_one({"user_id": body.user_id, "customer_name": u.get("name"), "mode": body.mode, "amount": amount, "reason": reason,
                                            "ref_id": ref_id, "balance_before": before["balance"], "balance_after": after["balance"],
                                            "admin_id": admin["id"], "admin_email": admin["email"], "created_at": now_iso()})
    await _log_security(admin["id"], f"wallet_{body.mode}", request, f"{u.get('email')} ₹{amount:g} — {reason}")
    await log_activity(admin, "wallet_adjusted", request, entity_type="wallet", entity_id=ref_id, entity_label=u.get("name", ""), client_id=body.user_id,
                       client_name=u.get("name", ""), status=body.mode, amount=amount, detail=f"{reason} · ₹{before['balance']:g} → ₹{after['balance']:g}")
    await push_service.notify_one({"user_id": body.user_id, "title": f"Wallet {'credited' if ttype == 'credit' else 'debited'} ₹{amount:g}",
                                       "body": f"{label}. Reason: {reason}", "link": "/app/wallet", "type": "wallet", "read": False, "created_at": now_iso()})
    return {"message": f"{u.get('name')}: ₹{before['balance']:g} → ₹{after['balance']:g}", "ref_id": ref_id, "wallet": after}


@api.get("/admin/customers/{uid}/detail")
async def admin_customer_detail(uid: str, admin: dict = Depends(require_perm("clients", "view"))):
    u = await db.users.find_one({"_id": ObjectId(uid), "role": "customer"}) if ObjectId.is_valid(uid) else None
    if not u:
        raise HTTPException(status_code=404, detail="Customer not found")
    pu = public_user(u)
    pu["wallet"] = await compute_wallet(uid)
    pu["profile_history"] = list(reversed(u.get("profile_history", [])))[:50]
    pu["kyc_history"] = list(reversed(u.get("kyc_history", [])))[:50]
    pu["email_history"] = list(reversed(u.get("email_history", [])))[:20]
    pu["pending_email_verification"] = u.get("pending_email_verification")
    adj = await db.wallet_adjustments.find({"user_id": uid}).sort("created_at", -1).to_list(50)
    pu["wallet_adjustments"] = [{**{k: v for k, v in a.items() if k != "_id"}, "id": str(a["_id"])} for a in adj]
    txns = await db.transactions.find({"user_id": uid}).sort("created_at", -1).to_list(30)
    pu["transactions"] = [{**{k: v for k, v in t.items() if k != "_id"}, "id": str(t["_id"])} for t in txns]
    return pu


@api.put("/admin/customers/{uid}/profile")
async def admin_update_profile(uid: str, body: ProfileIn, request: Request, admin: dict = Depends(require_perm("clients", "edit"))):
    if not ObjectId.is_valid(uid):
        raise HTTPException(status_code=404, detail="Customer not found")
    full = await _apply_profile_update(uid, body, admin.get("username") or admin["email"])
    await log_activity(admin, "customer_profile_edited", request, entity_type="customer", entity_id=full.get("referral_code", uid), entity_label=full.get("name", ""), client_id=uid, client_name=full.get("name", ""), status="updated")
    await push_service.notify_one({"user_id": uid, "title": "Profile updated", "body": "Radhika Traders updated your profile details. Open your profile to review them.",
                                   "link": "/app/profile", "type": "account", "read": False, "created_at": now_iso()})
    return public_user(full)


@api.put("/admin/customers/{uid}/kyc")
async def admin_edit_kyc(uid: str, body: KycIn, request: Request, admin: dict = Depends(require_perm("clients", "edit"))):
    u = await db.users.find_one({"_id": ObjectId(uid), "role": "customer"}) if ObjectId.is_valid(uid) else None
    if not u:
        raise HTTPException(status_code=404, detail="Customer not found")
    cur_status = u.get("kyc", {}).get("status", "not_submitted")
    full = await _apply_kyc(uid, body, admin.get("username") or admin["email"], keep_status="verified" if cur_status in ("not_submitted", "pending", "rejected", "verified") else cur_status)
    await push_service.notify_one({"user_id": uid, "title": "KYC details updated", "body": "Radhika Traders updated your KYC / bank details. Check your profile.",
                                       "link": "/app/profile", "type": "kyc", "read": False, "created_at": now_iso()})
    await log_activity(admin, "customer_kyc_edited", request, entity_type="kyc", entity_id=u.get("referral_code", uid), entity_label=u.get("name", ""), client_id=uid, client_name=u.get("name", ""), status="updated")
    return public_user(full)


@api.get("/admin/suspicious-signups")
async def admin_suspicious_signups(admin: dict = Depends(require_admin)):
    proj = {"name": 1, "email": 1, "mobile": 1, "referral_code": 1, "referred_by_code": 1, "created_at": 1, "signup_flags": 1, "signup_device": 1, "email_verified": 1, "account_status": 1, "kyc.status": 1}
    users = await db.users.find({"role": "customer", "account_status": {"$ne": "deleted"}, "$or": [{"signup_device.fp": {"$nin": ["", None]}}, {"signup_device.id": {"$nin": ["", None]}}, {"signup_device.ip": {"$nin": ["", None]}}]}, proj).sort("created_at", -1).to_list(5000)

    def row(u):
        return {"id": str(u["_id"]), "name": u.get("name"), "email": u.get("email"), "mobile": u.get("mobile"), "referral_code": u.get("referral_code"), "referred_by_code": u.get("referred_by_code") or "",
                "created_at": u.get("created_at"), "verified": bool(u.get("email_verified")), "kyc": (u.get("kyc") or {}).get("status", "not_submitted"), "flags": u.get("signup_flags") or {},
                "ip": (u.get("signup_device") or {}).get("ip", ""), "ua": (u.get("signup_device") or {}).get("ua", "")}

    def groups(keyf):
        g = {}
        for u in users:
            k = keyf(u)
            if k:
                g.setdefault(k, []).append(u)
        return [{"key": k, "count": len(v), "users": [row(u) for u in v]} for k, v in g.items() if len(v) > 1]

    dev = {}
    for u in users:
        d = u.get("signup_device") or {}
        k = d.get("fp") or d.get("id")
        if k:
            dev.setdefault(k, []).append(u)
    device_groups = sorted([{"key": k[:12], "count": len(v), "users": [row(u) for u in v]} for k, v in dev.items() if len(v) > 1], key=lambda x: -x["count"])
    ip_groups = sorted(groups(lambda u: (u.get("signup_device") or {}).get("ip")), key=lambda x: -x["count"])
    blocked = sum(1 for u in users if (u.get("signup_flags") or {}).get("same_device"))
    return {"device_groups": device_groups, "ip_groups": ip_groups, "blocked_count": blocked, "tracked": len(users)}


@api.get("/admin/dashboard")
async def admin_dashboard(admin: dict = Depends(require_admin)):
    cq = {"is_deleted": False}
    total_campaigns, live, paused, closed, enabled = await asyncio.gather(
        db.campaigns.count_documents(cq), db.campaigns.count_documents({**cq, "status": "live"}), db.campaigns.count_documents({**cq, "status": "paused"}),
        db.campaigns.count_documents({**cq, "status": "closed"}), db.campaigns.count_documents({**cq, "offer_enabled": True}))
    total_customers, earn, adj_earn, cust_oids, money, recent = await asyncio.gather(
        db.users.count_documents({"role": "customer", "email_verified": True}),
        db.transactions.aggregate([{"$match": {"type": "credit"}}, {"$group": {"_id": None, "s": {"$sum": "$amount"}}}]).to_list(1),
        db.transactions.aggregate([{"$match": {"type": "debit", "source": {"$exists": True, "$ne": None}}}, {"$group": {"_id": None, "s": {"$sum": "$amount"}}}]).to_list(1),
        db.users.distinct("_id", {"role": "customer", "account_status": {"$ne": "deleted"}}),
        wallet_rows("holding"),
        db.campaigns.find(cq).sort("updated_at", -1).to_list(5))
    total_earnings = (float(earn[0]["s"]) if earn else 0.0) - (float(adj_earn[0]["s"]) if adj_earn else 0.0)
    cust_ids = [str(i) for i in cust_oids]
    wd = {r["_id"]: r for r in await db.withdrawals.aggregate([{"$match": {"user_id": {"$in": cust_ids}}},
                                                                 {"$group": {"_id": "$status", "n": {"$sum": 1}, "s": {"$sum": "$amount"}}}]).to_list(20)}
    money = money["summary"]
    return {
        "total_campaigns": total_campaigns, "live": live, "paused": paused, "closed": closed,
        "enabled_offers": enabled, "disabled_offers": total_campaigns - enabled,
        "total_customers": total_customers,
        "total_wallet_balance": money["total_balance"],
        "total_pending_withdrawal_amount": money["total_pending"],
        "total_paid_amount": round(float(wd.get("paid", {}).get("s", 0)), 2),
        "total_payable": money["total_liability"],
        "customers_holding_money": money["customers"],
        "total_earnings": round(total_earnings, 2),
        "withdrawals_total": sum(r["n"] for r in wd.values()),
        "withdrawals_pending": wd.get("pending", {}).get("n", 0) + wd.get("approved", {}).get("n", 0),
        "withdrawals_paid": wd.get("paid", {}).get("n", 0),
        "recent_campaigns": [campaign_out(c) for c in recent],
    }


# ----------------------------- Image upload -----------------------------
@api.post("/upload")
async def upload_image(file: UploadFile = File(...), user: dict = Depends(get_current_user)):
    if user.get("role") != "admin" and not (file.content_type or "").startswith("image/"):
        raise HTTPException(status_code=400, detail="Only image files are allowed")
    ext = file.filename.split(".")[-1].lower() if "." in file.filename else "bin"
    ct = MIME_TYPES.get(ext, file.content_type or "application/octet-stream")
    path = f"{APP_NAME}/uploads/{uuid.uuid4().hex}.{ext}"
    data = await file.read()
    result = await asyncio.to_thread(put_object, path, data, ct)
    await db.files.insert_one({
        "storage_path": result["path"], "original_filename": file.filename,
        "content_type": ct, "size": result.get("size"), "is_deleted": False,
        "created_at": now_iso(),
    })
    backend = os.environ.get("PUBLIC_BASE", "")
    return {"path": result["path"], "url": f"/api/files/{result['path']}"}


@api.get("/files/{path:path}")
async def serve_file(path: str, request: Request):
    record = await db.files.find_one({"storage_path": path, "is_deleted": False})
    if not record:
        raise HTTPException(status_code=404, detail="File not found")
    fp = await asyncio.to_thread(cache_object, path)
    size = os.path.getsize(fp)
    ct = record.get("content_type") or "application/octet-stream"
    headers = {"Accept-Ranges": "bytes", "Cache-Control": "public, max-age=31536000, immutable"}
    start, end, status = 0, size - 1, 200
    rng = request.headers.get("range", "")
    if rng.startswith("bytes=") and size:
        a, _, b = rng[6:].partition("-")
        try:
            if a:
                start, end = int(a), (int(b) if b else size - 1)
            else:
                start = max(0, size - int(b))
        except ValueError:
            raise HTTPException(status_code=416, detail="Bad range")
        if start >= size or start > end:
            raise HTTPException(status_code=416, detail="Range not satisfiable", headers={"Content-Range": f"bytes */{size}"})
        end, status = min(end, size - 1), 206
        headers["Content-Range"] = f"bytes {start}-{end}/{size}"
    headers["Content-Length"] = str(end - start + 1)

    def body():
        with open(fp, "rb") as f:
            f.seek(start)
            left = end - start + 1
            while left > 0:
                chunk = f.read(min(256 * 1024, left))
                if not chunk:
                    break
                left -= len(chunk)
                yield chunk

    return StreamingResponse(body(), status_code=status, media_type=ct, headers=headers)


# ----------------------------- Share Kit (QR + poster) -----------------------------
def _share_origin(request: Request) -> str:
    return request.headers.get("origin") or _origin(request)


@api.get("/share/qr")
async def share_qr(url: str, size: int = 600, user: dict = Depends(get_current_user)):
    if not url.startswith(("http://", "https://")) or len(url) > 500:
        raise HTTPException(status_code=400, detail="Invalid URL")
    png = await asyncio.to_thread(qr_png, url, max(200, min(size, 1200)))
    return Response(content=png, media_type="image/png", headers={"Cache-Control": "private, max-age=86400"})


async def _logo_bytes(logo_url: str) -> Optional[bytes]:
    if not logo_url:
        return None
    try:
        if logo_url.startswith("http"):
            async with httpx.AsyncClient(timeout=10) as client:
                r = await client.get(logo_url)
                return r.content if r.status_code == 200 else None
        return (await asyncio.to_thread(get_object, logo_url))[0]
    except Exception:
        return None


async def _uploaded_poster(url: str):
    """Admin-uploaded poster bytes + content type, or None."""
    if not url:
        return None
    path = url.split("/api/files/", 1)[1] if "/api/files/" in url else url
    data = await _logo_bytes(path if not url.startswith("http") or "/api/files/" in url else url)
    if not data:
        return None
    ext = path.rsplit(".", 1)[-1].lower() if "." in path else "png"
    return data, MIME_TYPES.get(ext, "image/png"), ext


@api.get("/share/refer-poster")
async def share_refer_poster(request: Request, user: dict = Depends(get_current_user)):
    s = await get_settings()
    url = s.get("refer_poster_url", "")
    if not url:
        raise HTTPException(status_code=404, detail="No Refer & Earn poster uploaded")
    etag = f'W/"{hashlib.md5(url.encode()).hexdigest()}"'
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers={"ETag": etag, "Cache-Control": "private, no-cache"})
    up = await _uploaded_poster(url)
    if not up:
        raise HTTPException(status_code=404, detail="No Refer & Earn poster uploaded")
    data, ct, ext = up
    return Response(content=data, media_type=ct, headers={"Content-Disposition": f'inline; filename="refer-earn-{user.get("referral_code", "share")}.{ext}"', "Cache-Control": "private, no-cache", "ETag": etag})


_POSTER_CACHE: dict = {}  # etag -> png bytes (generated posters only; small LRU, ~100 KB each)


@api.get("/share/poster/{slug}")
async def share_poster(slug: str, request: Request, user: dict = Depends(get_current_user)):
    c = await db.campaigns.find_one({"slug": slug, "is_deleted": False})
    if not c:
        raise HTTPException(status_code=404, detail="Campaign not found")
    origin = _share_origin(request)
    link = (f"{origin}/join/{slug}?ref={user.get('referral_code')}" if any(f.get("enabled") for f in c.get("lead_fields", [])) else f"{origin}/api/go/{slug}?ref={user.get('referral_code')}") if user.get("referral_code") else f"{origin}/campaign/{slug}"
    mobile = user.get("mobile", "") if user.get("role") == "customer" else ""
    sig = "|".join(str(x) for x in (c.get("poster_url", ""), c.get("updated_at", ""), c.get("offer_name"), c.get("company"), c.get("customer_benefit"), c.get("benefits"), c.get("description"), c.get("logo_url"), link, user.get("name", ""), mobile))
    etag = f'W/"{hashlib.md5(sig.encode()).hexdigest()}"'
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers={"ETag": etag, "Cache-Control": "private, no-cache"})
    up = await _uploaded_poster(c.get("poster_url", ""))
    if up:
        data, ct, ext = up
        return Response(content=data, media_type=ct, headers={"Content-Disposition": f'inline; filename="{slug}-{user.get("referral_code", "share")}.{ext}"', "Cache-Control": "private, no-cache", "ETag": etag})
    png = _POSTER_CACHE.get(etag)
    if png is None:
        logo = await _logo_bytes(c.get("logo_url", ""))
        png = await asyncio.to_thread(poster_png, c, link, user.get("name", ""), logo, mobile)
        if len(_POSTER_CACHE) >= 40:
            _POSTER_CACHE.pop(next(iter(_POSTER_CACHE)))
        _POSTER_CACHE[etag] = png
    fname = f"{slug}-{user.get('referral_code', 'share')}.png"
    return Response(content=png, media_type="image/png", headers={"Content-Disposition": f'inline; filename="{fname}"', "Cache-Control": "private, no-cache", "ETag": etag})


# ----------------------------- Reports (admin -> publishers) -----------------------------
REPORT_TTL_DAYS = 7


async def _purge_expired_reports():
    now = now_iso()
    expired = await db.reports.find({"expires_at": {"$lte": now}}).to_list(500)
    for r in expired:
        await db.files.update_one({"storage_path": r["file_path"]}, {"$set": {"is_deleted": True}})
    if expired:
        await db.reports.delete_many({"_id": {"$in": [r["_id"] for r in expired]}})


def _report_out(r: dict, user_id: Optional[str] = None) -> dict:
    return {"id": str(r["_id"]), "title": r["title"], "note": r.get("note", ""), "file_name": r["file_name"], "content_type": r.get("content_type", ""),
            "size": r.get("size", 0), "created_at": r["created_at"], "expires_at": r["expires_at"], "audience": r.get("audience", "all"),
            "recipient_count": len(r.get("recipients", [])) if r.get("audience") == "selected" else None,
            "downloaded": user_id in (r.get("downloaded_by") or []) if user_id else None,
            "download_count": len(r.get("downloaded_by") or [])}


@api.post("/admin/reports")
async def admin_send_report(request: Request, background: BackgroundTasks, file: UploadFile = File(...), title: str = Form(...), note: str = Form(""),
                            audience: str = Form("all"), user_ids: str = Form(""), send_email: bool = Form(True), admin: dict = Depends(require_perm("reports", "edit"))):
    title = title.strip()[:120]
    if not title:
        raise HTTPException(status_code=400, detail="Title is required")
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Empty file")
    if len(data) > 25 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File too large (max 25 MB)")
    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else "bin"
    ct = MIME_TYPES.get(ext, file.content_type or "application/octet-stream")
    path = f"{APP_NAME}/reports/{uuid.uuid4().hex}.{ext}"
    stored = await asyncio.to_thread(put_object, path, data, ct)
    await db.files.insert_one({"storage_path": stored["path"], "original_filename": file.filename, "content_type": ct, "size": len(data), "is_deleted": False, "created_at": now_iso()})
    ids = [i.strip() for i in user_ids.split(",") if i.strip()] if audience == "selected" else []
    if audience == "selected" and not ids:
        raise HTTPException(status_code=400, detail="Select at least one publisher")
    q = {"role": "customer", "email_verified": True, "account_status": {"$nin": ["disabled", "deleted", "deactivated"]}}
    if audience == "selected":
        q["_id"] = {"$in": [ObjectId(i) for i in ids if ObjectId.is_valid(i)]}
    users = await db.users.find(q, {"email": 1, "name": 1}).to_list(10000)
    expires = (datetime.now(timezone.utc) + timedelta(days=REPORT_TTL_DAYS)).isoformat()
    doc = {"title": title, "note": note.strip()[:1000], "file_path": stored["path"], "file_name": file.filename, "content_type": ct, "size": len(data),
           "audience": "selected" if audience == "selected" else "all", "recipients": [str(u["_id"]) for u in users] if audience == "selected" else [],
           "created_at": now_iso(), "expires_at": expires, "created_by": admin["id"], "downloaded_by": []}
    res = await db.reports.insert_one(doc)
    if users:
        await push_service.notify_many([{"user_id": str(u["_id"]), "title": f"New report: {title}", "body": (note.strip()[:140] or "A new file has been shared with you. Download it from Reports."),
                                             "link": "/app/reports", "type": "report", "report_id": str(res.inserted_id), "read": False, "created_at": now_iso()} for u in users])
    origin = request.headers.get("origin") or str(request.base_url).rstrip("/")
    expires_on = datetime.fromisoformat(expires).astimezone(IST).strftime("%d %b %Y")
    if send_email:
        for u in users:
            background.add_task(send_report_email, u.get("email", ""), u.get("name", ""), title, note.strip(), f"{origin}/app/reports", expires_on)
    await _log_security(admin["id"], "report_sent", request, f"{title} -> {len(users)} publishers")
    await log_activity(admin, "report_sent", request, entity_type="report", entity_id=str(res.inserted_id), entity_label=title, status="sent", amount=len(users), detail=f"{audience} · {file.filename}")
    return {"message": f"Report sent to {len(users)} publisher{'s' if len(users) != 1 else ''}", "id": str(res.inserted_id), "recipients": len(users), "expires_at": expires}


@api.get("/admin/reports")
async def admin_list_reports(admin: dict = Depends(require_perm("reports", "view"))):
    await _purge_expired_reports()
    items = await db.reports.find({}).sort("created_at", -1).to_list(500)
    return [_report_out(r) for r in items]


@api.delete("/admin/reports/{rid}")
async def admin_delete_report(rid: str, request: Request, admin: dict = Depends(require_perm("reports", "edit"))):
    r = await db.reports.find_one({"_id": ObjectId(rid)}) if ObjectId.is_valid(rid) else None
    if not r:
        raise HTTPException(status_code=404, detail="Report not found")
    await db.files.update_one({"storage_path": r["file_path"]}, {"$set": {"is_deleted": True}})
    await db.reports.delete_one({"_id": r["_id"]})
    await db.notifications.delete_many({"type": "report", "report_id": rid})
    await log_activity(admin, "report_deleted", request, entity_type="report", entity_id=rid, entity_label=r.get("title", ""), status="deleted")
    return {"message": "Report deleted"}


def _report_access_q(user_id: str) -> dict:
    return {"expires_at": {"$gt": now_iso()}, "$or": [{"audience": "all"}, {"recipients": user_id}]}


@api.get("/reports")
async def my_reports(user: dict = Depends(get_current_user)):
    await _purge_expired_reports()
    items = await db.reports.find(_report_access_q(user["id"])).sort("created_at", -1).to_list(200)
    return [_report_out(r, user["id"]) for r in items]


@api.get("/reports/{rid}/download")
async def download_report(rid: str, user: dict = Depends(get_current_user)):
    r = await db.reports.find_one({"_id": ObjectId(rid), **_report_access_q(user["id"])}) if ObjectId.is_valid(rid) else None
    if not r:
        raise HTTPException(status_code=404, detail="Report not found or expired")
    data, ct = await asyncio.to_thread(get_object, r["file_path"])
    await db.reports.update_one({"_id": r["_id"]}, {"$addToSet": {"downloaded_by": user["id"]}})
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", r["file_name"])
    return Response(content=data, media_type=r.get("content_type") or ct, headers={"Content-Disposition": f'attachment; filename="{safe}"'})


# ----------------------------- Statements -----------------------------
def _statement_range(preset: Optional[str], date_from: Optional[str], date_to: Optional[str]) -> tuple[Optional[str], Optional[str], str]:
    """Resolve preset/custom range to ISO bounds (IST days) + a human label."""
    ist = timezone(timedelta(hours=5, minutes=30))
    today = datetime.now(ist).date()
    p = (preset or "all").lower()
    if p == "custom":
        if not date_from or not date_to:
            raise HTTPException(status_code=400, detail="Select both From and To dates")
        try:
            d1, d2 = date.fromisoformat(date_from), date.fromisoformat(date_to)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid date")
        if d1 > d2:
            d1, d2 = d2, d1
        label = f"{d1.strftime('%d %b %Y')} – {d2.strftime('%d %b %Y')}"
    else:
        d2 = today
        d1 = {"today": today, "yesterday": today - timedelta(days=1), "weekly": today - timedelta(days=6), "monthly": today - timedelta(days=29),
              "3m": today - timedelta(days=89), "6m": today - timedelta(days=179), "1y": today - timedelta(days=364)}.get(p)
        if p == "yesterday":
            d2 = d1
        if d1 is None:
            return None, None, "All time"
        label = {"today": "Today", "yesterday": "Yesterday", "weekly": "Last 7 days", "monthly": "Last 30 days", "3m": "Last 3 months", "6m": "Last 6 months", "1y": "Last 1 year"}[p] + f" ({d1.strftime('%d %b %Y')} – {d2.strftime('%d %b %Y')})"
    start = datetime.combine(d1, datetime.min.time(), tzinfo=ist).astimezone(timezone.utc).isoformat()
    end = datetime.combine(d2, datetime.max.time(), tzinfo=ist).astimezone(timezone.utc).isoformat()
    return start, end, label


async def _statement_rows(user_id: str, start: Optional[str] = None, end: Optional[str] = None):
    q = {"user_id": user_id}
    if start and end:
        q["created_at"] = {"$gte": start, "$lte": end}
    txns = await db.transactions.find(q).sort("created_at", -1).to_list(5000)
    rows = []
    for t in txns:
        rows.append({
            "Date": (t.get("created_at") or "")[:19].replace("T", " "),
            "Description": t.get("description", ""),
            "Type": t.get("type", "").upper(),
            "Amount": t.get("amount", 0),
            "Reference": t.get("ref_id", ""),
            "Status": t.get("status", ""),
        })
    return rows


@api.get("/statement")
async def download_statement(format: str = "csv", preset: Optional[str] = "all", date_from: Optional[str] = None, date_to: Optional[str] = None, user: dict = Depends(get_current_user)):
    return await _statement_file(user, format, preset, date_from, date_to)


@api.get("/admin/customers/{uid}/statement")
async def admin_customer_statement(uid: str, admin: dict = Depends(require_perm("payments", "view"))):
    u = await db.users.find_one({"_id": ObjectId(uid), "role": "customer"}) if ObjectId.is_valid(uid) else None
    if not u:
        raise HTTPException(status_code=404, detail="Customer not found")
    txns = await db.transactions.find({"user_id": uid}).sort("created_at", 1).to_list(5000)
    wds = await db.withdrawals.find({"user_id": uid}).sort("created_at", -1).to_list(5000)
    running, rows = 0.0, []
    for t in txns:
        amt = float(t.get("amount", 0))
        if t.get("type") == "credit":
            running += amt
        elif t.get("type") == "debit":
            running -= amt
        rows.append({"id": str(t["_id"]), "date": t.get("created_at"), "description": t.get("description", ""), "type": t.get("type", ""),
                     "amount": amt, "ref_id": t.get("ref_id", ""), "status": t.get("status", ""), "campaign_id": t.get("campaign_id"),
                     "created_by": t.get("created_by", ""), "running_balance": round(running, 2)})
    rows.reverse()
    k = u.get("kyc") or {}
    return {"customer": {**public_user(u), "bank_account": k.get("bank_account", ""), "ifsc": k.get("ifsc", ""), "account_holder": k.get("account_holder", ""), "upi": k.get("upi", "")},
            "wallet": await compute_wallet(uid), "transactions": rows,
            "withdrawals": [{"id": str(w["_id"]), "date": w.get("created_at"), "amount": w.get("amount"), "status": w.get("status"), "method": w.get("method", ""),
                             "details": w.get("details", ""), "utr": w.get("utr", ""), "admin_note": w.get("admin_note", ""), "paid_at": w.get("paid_at") or w.get("updated_at", "")} for w in wds]}


@api.get("/admin/customers/{uid}/statement/download")
async def admin_customer_statement_download(uid: str, format: str = "pdf", preset: Optional[str] = "all", date_from: Optional[str] = None, date_to: Optional[str] = None, admin: dict = Depends(require_perm("payments", "view"))):
    u = await db.users.find_one({"_id": ObjectId(uid), "role": "customer"}) if ObjectId.is_valid(uid) else None
    if not u:
        raise HTTPException(status_code=404, detail="Customer not found")
    return await _statement_file(public_user(u), format, preset, date_from, date_to)


async def _statement_file(user: dict, format: str, preset: Optional[str] = "all", date_from: Optional[str] = None, date_to: Optional[str] = None):
    start, end, period = _statement_range(preset, date_from, date_to)
    rows = await _statement_rows(user["id"], start, end)
    wallet = await compute_wallet(user["id"])
    credits = round(sum(r["Amount"] for r in rows if r["Type"] == "CREDIT"), 2)
    debits = round(sum(r["Amount"] for r in rows if r["Type"] == "DEBIT"), 2)
    tag = (preset or "all").lower() if (preset or "all").lower() != "custom" else f"{date_from}_{date_to}"
    fname = f"radhika_statement_{re.sub(r'[^a-z0-9]+', '_', (user.get('name') or '').lower()).strip('_') or 'customer'}_{tag}_{datetime.now().strftime('%Y%m%d')}"
    if format == "csv":
        import csv
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=["Date", "Description", "Type", "Amount", "Reference", "Status"])
        w.writeheader()
        w.writerows(rows)
        return Response(content=buf.getvalue(), media_type="text/csv",
                        headers={"Content-Disposition": f"attachment; filename={fname}.csv"})
    if format == "excel":
        buf = xlsx_bytes(rows, ["Date", "Description", "Type", "Amount", "Reference", "Status"], "Statement")
        return StreamingResponse(buf, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                 headers={"Content-Disposition": f"attachment; filename={fname}.xlsx"})
    if format == "pdf":
        from reportlab.lib.pagesizes import A4
        from reportlab.lib import colors
        from reportlab.lib.units import cm
        from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        buf = io.BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=A4, topMargin=1.5 * cm)
        styles = getSampleStyleSheet()
        title = ParagraphStyle("t", parent=styles["Title"], textColor=colors.HexColor("#991B1B"))
        elems = [Paragraph("RADHIKA TRADERS", title),
                 Paragraph("Wallet Statement · Trusted Partner for Financial Growth", styles["Normal"]),
                 Spacer(1, 10),
                 Paragraph(f"Account: {user.get('name')} ({user.get('email')})" + (f" · Mobile: {user.get('mobile')}" if user.get("mobile") else "") + (f" · ID: {user.get('referral_code')}" if user.get("referral_code") else ""), styles["Normal"]),
                 Paragraph(f"Available Balance: Rs. {wallet['balance']} | Total Earnings: Rs. {wallet['total_earnings']} | Withdrawn: Rs. {wallet['total_withdrawn']} | Pending Withdrawal: Rs. {wallet['pending_withdrawal']}", styles["Normal"]),
                 Spacer(1, 6),
                 Paragraph(f"<b>Statement Period:</b> {period} &nbsp;&nbsp;|&nbsp;&nbsp; Transactions: {len(rows)} &nbsp;&nbsp;|&nbsp;&nbsp; Credits in period: Rs. {credits} &nbsp;&nbsp;|&nbsp;&nbsp; Debits in period: Rs. {debits}", styles["Normal"]),
                 Spacer(1, 14)]
        data = [["Date", "Description", "Type", "Amount", "Reference", "Status"]]
        for r in rows:
            data.append([r["Date"], r["Description"], r["Type"], f"Rs.{r['Amount']}", r["Reference"], r["Status"]])
        if len(data) == 1:
            data.append(["-", "No transactions in this period", "-", "-", "-", "-"])
        table = Table(data, repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#991B1B")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]))
        elems.append(table)
        doc.build(elems)
        buf.seek(0)
        return StreamingResponse(buf, media_type="application/pdf",
                                 headers={"Content-Disposition": f"attachment; filename={fname}.pdf"})
    raise HTTPException(status_code=400, detail="Invalid format")


@api.get("/")
async def root():
    return {"message": "Radhika Traders API"}


# ----------------------------- Dedicated Customer Referral (separate from standard referral) -----------------------------
class DedicatedIn(BaseModel):
    user_id: str
    payout: float
    enabled: bool = True
    note: str = ""


class DedicatedPatch(BaseModel):
    payout: Optional[float] = None
    enabled: Optional[bool] = None
    note: str = ""


async def _ded_log(user_id: str, action: str, detail: str, by: str, amount: Optional[float] = None, extra: Optional[dict] = None):
    await db.dedicated_referral_log.insert_one({"user_id": user_id, "action": action, "detail": detail, "by": by, "amount": amount,
                                                **(extra or {}), "created_at": now_iso()})


async def pay_dedicated_referral(new_user: dict):
    code = new_user.get("referred_by_code")
    if not code or new_user.get("dedicated_referral_paid"):
        return
    referrer = await db.users.find_one({"referral_code": code, "role": "customer"}, {"_id": 1, "name": 1})
    if not referrer or str(referrer["_id"]) == str(new_user["_id"]):
        return
    rid = str(referrer["_id"])
    ded = await db.dedicated_referrals.find_one({"user_id": rid, "enabled": True})
    if not ded or float(ded.get("payout", 0)) <= 0:
        return
    claimed = await db.users.update_one({"_id": new_user["_id"], "dedicated_referral_paid": {"$ne": True}}, {"$set": {"dedicated_referral_paid": True}})
    if not claimed.modified_count:
        return
    amount = round(float(ded["payout"]), 2)
    ref_id = f"DREF-{uuid.uuid4().hex[:8].upper()}"
    await db.transactions.insert_one({"user_id": rid, "amount": amount, "type": "credit", "source": "dedicated_referral",
                                      "description": f"Dedicated referral payout - {new_user.get('name', 'new partner')} joined", "ref_id": ref_id,
                                      "campaign_id": None, "status": "completed", "created_at": now_iso()})
    await db.dedicated_referrals.update_one({"_id": ded["_id"]}, {"$inc": {"eligible_count": 1, "total_earned": amount}, "$set": {"last_referral_at": now_iso()}})
    await _ded_log(rid, "referral_paid", f"{new_user.get('name', '')} ({new_user.get('email', '')}) joined via referral", "system", amount,
                   {"referred_user_id": str(new_user["_id"]), "ref_id": ref_id})
    await push_service.notify_one({"user_id": rid, "title": f"₹{amount:g} dedicated referral bonus", "body": f"{new_user.get('name', 'A new partner')} joined with your link.",
                                       "link": "/app/wallet", "type": "wallet", "read": False, "created_at": now_iso()})


async def _ded_out(d: dict) -> dict:
    u = await db.users.find_one({"_id": ObjectId(d["user_id"])}, {"name": 1, "referral_code": 1, "mobile": 1, "email": 1, "account_status": 1})
    referral_count = await db.users.count_documents({"referred_by_user_id": d["user_id"]})
    return {"id": str(d["_id"]), "user_id": d["user_id"], "name": (u or {}).get("name", "—"), "customer_id": (u or {}).get("referral_code", ""),
            "mobile": (u or {}).get("mobile", ""), "email": (u or {}).get("email", ""), "account_status": (u or {}).get("account_status", "active"),
            "payout": d.get("payout", 0), "enabled": d.get("enabled", False), "referral_count": referral_count,
            "eligible_count": d.get("eligible_count", 0), "total_earned": round(d.get("total_earned", 0), 2),
            "created_at": d.get("created_at"), "updated_at": d.get("updated_at"), "last_referral_at": d.get("last_referral_at", "")}


@api.get("/admin/dedicated-referrals")
async def ded_list(admin: dict = Depends(require_admin)):
    items = await db.dedicated_referrals.find().sort("updated_at", -1).to_list(500)
    return [await _ded_out(d) for d in items]


@api.get("/admin/dedicated-referrals/search")
async def ded_search(q: str = "", admin: dict = Depends(require_admin)):
    term = (q or "").strip()
    base = {"role": "customer", "email_verified": True, "account_status": {"$nin": ["deleted", "disabled"]}}
    if term:
        rx = {"$regex": re.escape(term), "$options": "i"}
        base["$or"] = [{"name": rx}, {"referral_code": term.upper()}, {"mobile": rx}, {"email": rx}]
    users = await db.users.find(base, {"name": 1, "referral_code": 1, "mobile": 1, "email": 1, "kyc.status": 1, "created_at": 1}).sort("name", 1).to_list(1000)
    existing = {d["user_id"]: d for d in await db.dedicated_referrals.find({"user_id": {"$in": [str(u["_id"]) for u in users]}}).to_list(1000)}
    return [{"user_id": str(u["_id"]), "name": u.get("name"), "customer_id": u.get("referral_code"), "mobile": u.get("mobile"), "email": u.get("email"),
             "kyc_status": (u.get("kyc") or {}).get("status", "not_submitted"), "joined_at": u.get("created_at"),
             "dedicated": {"enabled": existing[str(u["_id"])].get("enabled"), "payout": existing[str(u["_id"])].get("payout")} if str(u["_id"]) in existing else None} for u in users]


@api.post("/admin/dedicated-referrals")
async def ded_create(body: DedicatedIn, admin: dict = Depends(require_admin)):
    if body.payout < 0:
        raise HTTPException(status_code=400, detail="Payout cannot be negative")
    u = await db.users.find_one({"_id": ObjectId(body.user_id), "role": "customer"}) if ObjectId.is_valid(body.user_id) else None
    if not u:
        raise HTTPException(status_code=404, detail="Customer not found")
    existing = await db.dedicated_referrals.find_one({"user_id": body.user_id})
    if existing:
        raise HTTPException(status_code=400, detail="Dedicated referral already exists for this customer — edit it instead")
    doc = {"user_id": body.user_id, "payout": round(body.payout, 2), "enabled": body.enabled, "eligible_count": 0, "total_earned": 0.0,
           "created_by": admin["email"], "created_at": now_iso(), "updated_at": now_iso()}
    res = await db.dedicated_referrals.insert_one(doc)
    await _ded_log(body.user_id, "enabled" if body.enabled else "created_disabled", f"Dedicated referral set at ₹{body.payout:g}" + (f" · {body.note}" if body.note else ""), admin["email"], body.payout)
    return await _ded_out(await db.dedicated_referrals.find_one({"_id": res.inserted_id}))


@api.patch("/admin/dedicated-referrals/{uid}")
async def ded_update(uid: str, body: DedicatedPatch, admin: dict = Depends(require_admin)):
    d = await db.dedicated_referrals.find_one({"user_id": uid})
    if not d:
        raise HTTPException(status_code=404, detail="Dedicated referral not found")
    upd = {"updated_at": now_iso(), "updated_by": admin["email"]}
    if body.payout is not None:
        if body.payout < 0:
            raise HTTPException(status_code=400, detail="Payout cannot be negative")
        upd["payout"] = round(body.payout, 2)
        if upd["payout"] != d.get("payout"):
            await _ded_log(uid, "payout_changed", f"Payout ₹{d.get('payout', 0):g} → ₹{upd['payout']:g}" + (f" · {body.note}" if body.note else ""), admin["email"], upd["payout"])
    if body.enabled is not None and body.enabled != d.get("enabled"):
        upd["enabled"] = body.enabled
        await _ded_log(uid, "enabled" if body.enabled else "disabled", ("Enabled" if body.enabled else "Disabled") + (f" · {body.note}" if body.note else ""), admin["email"])
    await db.dedicated_referrals.update_one({"_id": d["_id"]}, {"$set": upd})
    return await _ded_out(await db.dedicated_referrals.find_one({"_id": d["_id"]}))


@api.get("/admin/dedicated-referrals/{uid}/log")
async def ded_log(uid: str, admin: dict = Depends(require_admin)):
    items = await db.dedicated_referral_log.find({"user_id": uid}).sort("created_at", -1).to_list(200)
    referred = await db.users.find({"referred_by_user_id": uid}, {"name": 1, "email": 1, "created_at": 1, "dedicated_referral_paid": 1, "kyc.status": 1}).sort("created_at", -1).to_list(200)
    return {"log": [{**{k: v for k, v in i.items() if k != "_id"}, "id": str(i["_id"])} for i in items],
            "referrals": [{"id": str(r["_id"]), "name": r.get("name"), "email": r.get("email"), "joined_at": r.get("created_at"),
                           "eligible": bool(r.get("dedicated_referral_paid")), "kyc_status": r.get("kyc", {}).get("status", "not_submitted")} for r in referred]}


_emp_router = build_employee_router(db, require_admin, log_activity, public_user)
api.include_router(_emp_router)


async def announce_story(story: dict):
    """Bell + web-push to every active customer the moment an admin publishes/republishes a story."""
    customers = await _active_customers()
    if not customers:
        return
    title = f"New Story: {story.get('title') or story.get('category') or 'Radhika Traders'}"
    body = (story.get("caption") or "Tap to watch the latest update from Radhika Traders.")[:160]
    link = f"/app/dashboard?story={story['id']}"
    await push_service.notify_many([{"user_id": str(u["_id"]), "title": title, "body": body, "link": link, "type": "story",
                                     "story_id": story["id"], "read": False, "created_at": now_iso()} for u in customers])
    await db.broadcasts.insert_one({"kind": "story", "subject": title, "message": body, "audience": "all", "recipients": len(customers), "sent": 0, "failed": 0, "queued": 0,
                                    "channels": ["in_app", "push"], "created_at": now_iso()})


PROOF_RETENTION_DAYS = 60


async def cleanup_payment_proofs():
    """Payment screenshots are only needed briefly for dispute handling; drop the file after PROOF_RETENTION_DAYS (UTR stays)."""
    cutoff = (datetime.now(timezone.utc) - timedelta(days=PROOF_RETENTION_DAYS)).isoformat()
    cur = db.withdrawals.find({"status": "paid", "proof_url": {"$regex": "^/api/files/"}, "paid_at": {"$lt": cutoff}}, {"proof_url": 1})
    n = 0
    async for w in cur:
        path = w["proof_url"][len("/api/files/"):]
        await db.files.update_one({"storage_path": path}, {"$set": {"is_deleted": True, "deleted_at": now_iso()}})
        try:
            await asyncio.to_thread(delete_object, path)
        except Exception as e:
            logger.warning("proof delete failed for %s: %s", path, e)
        await db.withdrawals.update_one({"_id": w["_id"]}, {"$set": {"proof_url": "", "proof_expired_at": now_iso()}})
        n += 1
    logger.info("payment proof cleanup: %d screenshot(s) expired", n)


_stories_router = build_stories_router(db, require_perm, get_current_user, log_activity, announce=announce_story, extra_cleanup=cleanup_payment_proofs)
api.include_router(_stories_router)
api.include_router(build_employee_kyc_router(db, require_admin, _emp_router.require_employee, log_activity, pan_error, aadhaar_error, lookup_ifsc_info))
from app_lock_routes import build_app_lock_router  # noqa: E402
api.include_router(build_app_lock_router(db, get_current_user, hash_password, verify_password, send_otp_email, log_activity))
from passkey_login import build_passkey_router  # noqa: E402
api.include_router(build_passkey_router(db, create_access_token, public_user, _log_security, two_factor.issue_trusted))
api.include_router(build_attendance_router(db, require_admin, _emp_router.require_employee, log_activity))
api.include_router(build_leave_router(db, require_admin, _emp_router.require_employee, log_activity))
api.include_router(build_contact_router(db, require_admin, log_activity))
api.include_router(build_team_router(db, require_admin, log_activity))
api.include_router(build_about_router(db, require_admin, log_activity))
api.include_router(build_home_stats_router(db, require_admin, log_activity))
api.include_router(build_ebook_router(db, get_current_user, require_admin, log_activity))
from pan_routes import build_router as build_pan_router  # noqa: E402
api.include_router(build_pan_router(db, get_current_user, require_admin))
api.include_router(build_search_router(db, get_current_user, has_perm))


async def _optional_user(request: Request):
    try:
        return await get_current_user(request)
    except HTTPException:
        return None


api.include_router(build_festival_router(db, require_admin, _optional_user, log_activity))
api.include_router(build_password_reset_router(db, get_current_user, _log_security, public_user))
api.include_router(assistant_routes.build_router(db, get_current_user, compute_wallet, push_service, log_activity))
rewards_api = rewards.build(db, get_settings, compute_wallet, push_service, log_activity, require_perm, require_admin, get_current_user, _signup_dup, lock_signup_bonus)
api.include_router(rewards_api)


async def _admin_emails() -> list:
    admins = await db.users.find({"role": "admin"}, {"email": 1}).to_list(10)
    return sorted({a["email"].lower() for a in admins if a.get("email")} | {os.environ.get("ADMIN_EMAIL", "").lower(), contact_settings.CONTACT["owner_email"].lower()} - {""})


visits_api = visits.build(db, require_admin, email_service.send_email, email_service._wrap, _admin_emails)
api.include_router(visits_api)
from account_deletion_routes import build_router as build_account_deletion_router  # noqa: E402
api.include_router(build_account_deletion_router(db, get_current_user, require_admin, _admin_emails, email_service.send_email, email_service._wrap, push_service.notify_one, now_iso))
api.include_router(lead_timeline.build_router(db, get_current_user, require_perm))
app.include_router(api)
app.add_middleware(GZipMiddleware, minimum_size=1024)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def _fresh_contact(request: Request, call_next):
    await contact_settings.refresh_if_stale(db, ttl=60.0)
    if request.url.path.startswith("/api/"):
        await office_timing.refresh(db)
        await attendance_policy.refresh(db)
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers.setdefault("X-Robots-Tag", "noindex, nofollow")
    if request.url.path.startswith("/api/files/"):
        response.headers.setdefault("Cache-Control", "public, max-age=86400, immutable")
    return response


@app.on_event("startup")
async def startup():
    await contact_settings.load_contact(db)
    await staff_gates.load(db)
    await office_timing.load(db)
    await attendance_policy.load(db)
    email_service.set_db(db)
    try:  # anything queued before this boot that is already older than the max age is stale — expire it so nothing old goes out when the provider quota resets
        n = await email_service.expire_stale(reason="expired at server restart — stale queue is never sent late")
        if n:
            logger.info(f"startup: expired {n} stale queued email(s)")
    except Exception as e:
        logger.warning(f"startup outbox expiry failed: {e}")
    try:
        s = await get_settings()
        if s["signup_bonus_enabled"] and float(s["signup_bonus"] or 0) > 0:
            await db.users.update_many({"role": "customer", "welcome.signup_bonus": {"$exists": False}}, {"$set": {"welcome.signup_bonus": float(s["signup_bonus"])}})
    except Exception as e:
        logger.warning(f"signup bonus freeze migration skipped: {e}")
    # Indexes + one-time backfills run once per SCHEMA_VERSION (idempotent; marker in db.meta) instead of on every boot/restart.
    meta = await db.meta.find_one({"_id": "schema"})
    if meta and meta.get("version") == SCHEMA_VERSION:
        logger.info("startup: schema up to date, skipping index/migration pass")
    else:
        await _ensure_schema()
        await db.meta.update_one({"_id": "schema"}, {"$set": {"version": SCHEMA_VERSION, "applied_at": now_iso()}}, upsert=True)
    await _seed_admin()


SCHEMA_VERSION = 20261104


async def _ensure_schema():
    try:
        await db.users.create_index("email", unique=True)
        await db.otp_codes.create_index("email")
        await db.login_attempts.create_index("identifier", unique=True)
        await db.reports.create_index("expires_at")
        await db.campaigns.create_index("slug")
        for coll, key in (("users", "referral_code"), ("users", "mobile"), ("users", "role"), ("leads", "partner_id"), ("leads", "created_at"), ("leads", "campaign_id"), ("leads", "status"), ("leads", "user_id"),
                          ("transactions", "user_id"), ("transactions", "created_at"), ("withdrawals", "user_id"), ("withdrawals", "status"), ("withdrawals", "created_at"), ("notifications", "user_id"), ("clicks", "user_id"),
                          ("clicks", "campaign_id"), ("banners", "order"), ("wallet_adjustments", "user_id"), ("attendance", "date"), ("attendance", "status"), ("salary_audit", "employee_id"), ("salary_audit", "month"),
                          ("login_history", "user_id"), ("security_logs", "user_id"), ("files", "storage_path"),
                          ("activity_logs", "actor_id"), ("activity_logs", "action"), ("activity_logs", "created_at"), ("activity_logs", "campaign_id"), ("activity_logs", "actor_role"),
                          ("attendance_reminders", "date"), ("cron_runs", "run_id"),
                          ("users", "name"), ("leads", "lead_id"), ("leads", "mobile"), ("leads", "customer_name"), ("transactions", "ref_id"), ("withdrawals", "user_mobile"), ("campaigns", "offer_name")):
            await db[coll].create_index(key)
        await db.users.create_index("username", unique=True, partialFilterExpression={"username": {"$type": "string"}})
        await db.leads.create_index("submit_key", unique=True, partialFilterExpression={"submit_key": {"$type": "string"}})
        await db.transactions.create_index("signup_bonus_for", unique=True, partialFilterExpression={"signup_bonus_for": {"$type": "string"}})
        await db.signup_bonus_log.create_index("user_id")
        await db.pwd_reset_otps.create_index("email")
        await db.otp_locks.create_index("identifier", unique=True)
        await db.admin_devices.create_index([("user_id", 1), ("fingerprint", 1)], unique=True)
        await db.admin_trusted_devices.create_index([("user_id", 1), ("token_hash", 1)])
        await db.attendance.create_index([("employee_id", 1), ("date", 1)], unique=True)
        await db.salary_adjustments.create_index([("employee_id", 1), ("month", 1)], unique=True)
        for coll, keys in (("users", [("role", 1), ("email_verified", 1), ("account_status", 1), ("created_at", -1)]), ("users", [("role", 1), ("kyc.status", 1), ("kyc.submitted_at", -1)]),
                           ("transactions", [("user_id", 1), ("type", 1)]), ("transactions", [("user_id", 1), ("created_at", -1)]), ("withdrawals", [("user_id", 1), ("status", 1)]),
                           ("notifications", [("user_id", 1), ("created_at", -1)]), ("leads", [("partner_id", 1), ("created_at", -1)]), ("activity_logs", [("actor_id", 1), ("created_at", -1)]),
                           ("users", [("signup_device.fp", 1)]), ("users", [("signup_device.id", 1)]), ("users", [("signup_device.ip", 1)]), ("webauthn_credentials", [("user_id", 1), ("rp_id", 1)]), ("app_lock_otps", [("user_id", 1)])):
            await db[coll].create_index(keys)
        await db.webauthn_credentials.create_index([("user_id", 1), ("credential_id", 1)], unique=True)
        await db.webauthn_challenges.create_index([("user_id", 1), ("ceremony", 1)])
        for k in ("pan", "mobile", "email"):
            await db.leads.create_index([("campaign_id", 1), (f"dup_keys.{k}", 1)])
        async for l in db.leads.find({"dup_keys": {"$exists": False}}, {"data": 1}):
            await db.leads.update_one({"_id": l["_id"]}, {"$set": {"dup_keys": lead_dup_keys(l.get("data") or {})}})
        async for l in db.leads.find({"$or": [{"token": {"$exists": False}}, {"token": ""}]}, {"_id": 1}):
            await db.leads.update_one({"_id": l["_id"]}, {"$set": {"token": new_lead_token()}})
        await db.leads.create_index("token", unique=True, partialFilterExpression={"token": {"$type": "string"}})
        await db.scratch_cards.update_many({"kind": {"$exists": False}}, {"$set": {"kind": "bonus"}})
        try:
            await db.scratch_cards.drop_index("lead_id_1")
        except Exception:
            pass
        await db.scratch_cards.create_index([("lead_id", 1), ("kind", 1)], unique=True, partialFilterExpression={"active": True})
        await db.scratch_cards.create_index([("user_id", 1), ("status", 1)])
        await db.pending_adjustments.create_index([("user_id", 1), ("status", 1)])
        await visits_api.ensure_indexes()
    except Exception as e:
        logger.warning(f"Index creation: {e}")


async def _seed_admin():
    admin_email = os.environ["ADMIN_EMAIL"].lower()
    admin_password = os.environ["ADMIN_PASSWORD"]
    existing = await db.users.find_one({"email": admin_email})
    if not existing:
        await db.users.insert_one({
            "name": "Harish Bhati", "email": admin_email,
            "password_hash": hash_password(admin_password), "role": "admin",
            "email_verified": True, "referral_code": generate_referral_code(),
            "mobile": "6376541191", "address": "Bada Gawali Pura Rd, Chhawani Naka, Agar, Madhya Pradesh 465441",
            "kyc": {"status": "verified"}, "bank": {}, "created_at": now_iso(),
        })
        logger.info("Admin seeded")
    elif existing.get("role") != "admin":
        await db.users.update_one({"email": admin_email}, {"$set": {"role": "admin"}})
    try:
        init_storage()
        logger.info("Storage initialized")
    except Exception as e:
        logger.error(f"Storage init failed: {e}")
    await seed_demo_data()


async def seed_demo_data():
    for name in ["Demat", "Mutual Fund", "Savings A/C", "Credit Card", "Insurance", "Loan", "Digital Marketing"]:
        if not await db.categories.find_one({"slug": slugify(name)}):
            await db.categories.insert_one({"name": name, "slug": slugify(name), "enabled": True,
                                            "is_deleted": False, "created_at": now_iso()})


@app.on_event("shutdown")
async def shutdown():
    client.close()

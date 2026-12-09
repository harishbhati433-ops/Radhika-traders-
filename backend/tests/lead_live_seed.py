# Seed/cleanup helpers for lead live-status tests: TEST_ customer + archived TEST_ campaigns (Lump Sum / First Trade / Account Opening) + TEST_ leads (DB only, no announcements)
import json, random, sys, time, uuid
from bson import ObjectId
sys.path.insert(0, "/app/backend/tests")
from helpers_deletion import BASE_URL, UA, db, create_customer, admin_token  # noqa: F401


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime())


def make_campaign(ctype):
    doc = {"offer_name": f"TEST_Live {ctype} {random.randint(1000, 9999)}", "company": "TEST_Co", "campaign_type": ctype, "payout_amount": 300,
           "status": "paused", "offer_enabled": False, "is_deleted": True, "slug": f"test-live-{uuid.uuid4().hex[:6]}", "lead_fields": [],
           "affiliate_links": [], "created_at": now(), "updated_at": now()}
    return str(db.campaigns.insert_one(doc).inserted_id)


def make_lead(cid, cust):
    c = db.campaigns.find_one({"_id": ObjectId(cid)})
    m = f"9{random.randint(100000000, 999999999)}"
    u = db.users.find_one({"_id": ObjectId(cust["id"])})
    doc = {"lead_id": f"LD-{uuid.uuid4().hex[:8].upper()}", "token": f"RT-T{uuid.uuid4().hex[:7].upper()}", "campaign_id": cid, "campaign_name": c["offer_name"], "slug": c["slug"],
           "campaign_link": "", "ref_code": u["referral_code"], "partner_id": cust["id"], "partner_name": u["name"], "data": {"name": f"TEST_Lead {m[-4:]}", "mobile": m},
           "customer_name": f"TEST_Lead {m[-4:]}", "mobile": m, "email": "", "status": "pending", "account_status": "pending", "reject_reason": "",
           "created_at": now(), "updated_at": now(), "dup_keys": [], "submit_key": f"test-{uuid.uuid4().hex}"}
    return str(db.leads.insert_one(doc).inserted_id)


def cleanup(ctx):
    for lid in ctx.get("leads", []):
        db.transactions.delete_many({"lead_id": lid})
        db.scratch_cards.delete_many({"lead_id": lid})
        db.pending_adjustments.delete_many({"lead_id": lid})
        db.leads.delete_one({"_id": ObjectId(lid)})
    for cid in ctx.get("campaigns", []):
        db.campaigns.delete_one({"_id": ObjectId(cid), "offer_name": {"$regex": "^TEST_Live"}})
    if ctx.get("cust_id"):
        db.notifications.delete_many({"user_id": ctx["cust_id"]})
        db.transactions.delete_many({"user_id": ctx["cust_id"]})
        db.scratch_cards.delete_many({"user_id": ctx["cust_id"]})
        db.users.delete_one({"_id": ObjectId(ctx["cust_id"]), "name": {"$regex": "^TEST_"}})


if __name__ == "__main__":
    if sys.argv[1] == "create":
        cust = create_customer()
        tok = requests_tok = __import__("requests").post(f"{BASE_URL}/api/auth/login", json={"email": cust["email"], "password": cust["password"]}, headers={"User-Agent": UA}).json()
        camps = {t: make_campaign(t) for t in ("Lump Sum", "First Trade", "Account Opening")}
        leads = {t: make_lead(cid, cust) for t, cid in camps.items()}
        at = admin_token()
        me = __import__("requests").get(f"{BASE_URL}/api/auth/me", headers={"Authorization": f"Bearer {at}", "User-Agent": UA}).json()
        ctx = {"cust_id": cust["id"], "cust_token": tok.get("token") or tok.get("access_token"), "campaigns": list(camps.values()), "camp_by_type": camps,
               "leads": list(leads.values()), "lead_by_type": leads, "admin_token": at, "admin_id": me.get("id") or me.get("user", {}).get("id")}
        json.dump(ctx, open("/tmp/live_ctx.json", "w"))
        print(json.dumps({k: v for k, v in ctx.items() if "token" not in k}))
    else:
        cleanup(json.load(open("/tmp/live_ctx.json")))
        print("cleaned")

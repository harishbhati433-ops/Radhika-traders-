# Issued scratch cards must survive admin turning scratch/extra switches OFF (iteration 49)
import sys
import time
import random
import pytest
import requests
from bson import ObjectId

sys.path.insert(0, "/app/backend/tests")
from helpers_deletion import BASE_URL, UA, db, create_customer, customer_token, admin_token  # noqa: E402

SETTING_KEYS = ("extra_bonus_enabled", "extra_bonus_mode", "extra_bonus_amount", "extra_bonus_percent", "scratch_enabled",
                "scratch_mode", "scratch_percent", "scratch_amount", "scratch_min", "scratch_max")


@pytest.fixture(scope="module")
def ctx():
    orig = db.settings.find_one({"key": "app"}, {k: 1 for k in SETTING_KEYS}) or {}
    orig = {k: orig[k] for k in SETTING_KEYS if k in orig}
    camp = db.campaigns.find_one({"slug": "axis-mutual-fund-sip"})
    c = create_customer()
    uid = c["id"]
    pan = f"TSTZ{random.randint(10000, 99999)}Z"
    db.users.update_one({"_id": ObjectId(uid)}, {"$set": {"kyc.pan": pan}})
    ts = time.strftime("%Y-%m-%dT%H:%M:%S+00:00")
    db.transactions.insert_one({"user_id": uid, "amount": 50.0, "type": "bonus", "status": "locked", "source": "signup_bonus", "signup_bonus_for": uid,
                                "description": "TEST_ bonus", "created_at": ts})
    leads = []
    for i in range(2):
        leads.append(str(db.leads.insert_one({"lead_id": f"TEST_SO{i}{random.randint(1000, 9999)}", "partner_id": uid, "partner_name": "TEST_", "campaign_id": str(camp["_id"]),
                                              "campaign_name": camp.get("name", "TEST"), "customer_name": "TEST_Lead", "status": "pending", "account_status": "pending",
                                              "data": {}, "created_at": ts, "updated_at": ts}).inserted_id))
    at = admin_token()
    c["ah"] = {"User-Agent": UA, "Authorization": f"Bearer {at}"}
    tok = customer_token(c).json()
    c["h"] = {"User-Agent": UA, "Authorization": f"Bearer {tok.get('token') or tok.get('access_token')}"}
    c["leads"] = leads
    yield c
    r = requests.put(f"{BASE_URL}/api/admin/rewards/settings", json={**orig, "scratch_enabled": True, "extra_bonus_enabled": False} if not orig else orig, headers=c["ah"])
    print("restore settings", r.status_code, r.json())
    db.scratch_cards.delete_many({"user_id": uid})
    db.transactions.delete_many({"user_id": uid})
    db.notifications.delete_many({"user_id": uid})
    db.leads.delete_many({"_id": {"$in": [ObjectId(x) for x in leads]}})
    db.users.delete_one({"_id": ObjectId(uid)})


def _put(ctx, body):
    r = requests.put(f"{BASE_URL}/api/admin/rewards/settings", json=body, headers=ctx["ah"])
    assert r.status_code == 200, r.text
    return r.json()


def _cards(ctx):
    r = requests.get(f"{BASE_URL}/api/scratch-cards", headers=ctx["h"])
    assert r.status_code == 200, r.text
    return r.json()


def test_01_issue_cards_with_switches_on(ctx):
    s = _put(ctx, {"scratch_enabled": True, "extra_bonus_enabled": True, "extra_bonus_mode": "fixed", "extra_bonus_amount": 10, "scratch_mode": "percent", "scratch_percent": 5})
    assert s["scratch_enabled"] and s["extra_bonus_enabled"]
    r = requests.patch(f"{BASE_URL}/api/admin/leads/{ctx['leads'][0]}", json={"status": "approved"}, headers=ctx["ah"])
    assert r.status_code == 200, r.text
    rw = r.json()["rewards"]
    assert rw.get("card") and rw.get("extra_card"), rw
    d = _cards(ctx)
    kinds = sorted(c["kind"] for c in d["cards"])
    assert kinds == ["bonus", "extra"]
    ctx["bonus_card"] = rw["card"]; ctx["extra_card"] = rw["extra_card"]


def test_02_switch_off_cards_still_issued(ctx):
    s = _put(ctx, {"scratch_enabled": False, "extra_bonus_enabled": False})
    assert s["scratch_enabled"] is False and s["extra_bonus_enabled"] is False
    d = _cards(ctx)
    st = {c["id"]: c["status"] for c in d["cards"]}
    assert st == {ctx["bonus_card"]: "issued", ctx["extra_card"]: "issued"}, st
    assert d["rules"]["scratch_enabled"] is False and d["rules"]["extra_bonus_enabled"] is False
    db_st = {str(c["_id"]): (c["status"], c["active"]) for c in db.scratch_cards.find({"user_id": ctx["id"]})}
    assert all(v == ("issued", True) for v in db_st.values()), db_st


def test_03_new_lead_while_off_issues_no_cards(ctx):
    r = requests.patch(f"{BASE_URL}/api/admin/leads/{ctx['leads'][1]}", json={"status": "approved"}, headers=ctx["ah"])
    assert r.status_code == 200, r.text
    rw = r.json()["rewards"]
    assert not rw.get("card") and not rw.get("extra_card"), rw
    assert db.scratch_cards.count_documents({"user_id": ctx["id"]}) == 2
    assert db.scratch_cards.count_documents({"lead_id": ctx["leads"][1]}) == 0


def test_04_scratch_bonus_while_off(ctx):
    before = requests.get(f"{BASE_URL}/api/scratch-cards", headers=ctx["h"]).json()["bonus"]
    w0 = db.transactions.count_documents({"user_id": ctx["id"], "source": "scratch_reward"})
    r = requests.post(f"{BASE_URL}/api/scratch-cards/{ctx['bonus_card']}/scratch", headers=ctx["h"])
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["amount"] == 25, d
    assert d["bonus"]["remaining"] == round(before["remaining"] - 25, 2)
    assert d["wallet"]["balance"] >= 25
    assert db.transactions.count_documents({"user_id": ctx["id"], "source": "scratch_reward"}) == w0 + 1
    ctx["bal_after_bonus"] = d["wallet"]["balance"]


def test_05_scratch_extra_while_off(ctx):
    r = requests.post(f"{BASE_URL}/api/scratch-cards/{ctx['extra_card']}/scratch", headers=ctx["h"])
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["kind"] == "extra" and d["amount"] == 10
    assert round(d["wallet"]["balance"] - ctx["bal_after_bonus"], 2) == 10
    t = db.transactions.find_one({"user_id": ctx["id"], "source": "lead_extra_bonus", "scratch_id": ctx["extra_card"]})
    assert t and t["amount"] == 10 and t["type"] == "credit"
    st = {c["id"]: c["status"] for c in _cards(ctx)["cards"]}
    assert st == {ctx["bonus_card"]: "scratched", ctx["extra_card"]: "scratched"}
    # rescratch blocked
    assert requests.post(f"{BASE_URL}/api/scratch-cards/{ctx['extra_card']}/scratch", headers=ctx["h"]).status_code == 400

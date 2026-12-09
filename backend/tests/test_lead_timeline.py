# Lead journey timeline: /my-leads/{id}, /admin/leads/{id}/journey, admin status history, fund -> celebrations
import os, sys, random, time
import pytest
import requests

sys.path.insert(0, "/app/backend/tests")
sys.path.insert(0, "/app/backend")
from helpers_deletion import BASE_URL, UA, db, admin_token  # noqa: E402
import lead_timeline  # noqa: E402

SLUG = "axis-mutual-fund-sip"
CUST = {"email": "testcust@example.com", "password": "Test@1234"}
REF = "RTA12499"
CREATED = []  # lead _id strings


def _cleanup_lead(lid):
    db.transactions.delete_many({"lead_id": lid})
    db.scratch_cards.delete_many({"lead_id": lid})
    db.pending_adjustments.delete_many({"lead_id": lid})
    lead = db.leads.find_one({"_id": __import__("bson").ObjectId(lid)})
    if lead:
        db.notifications.delete_many({"user_id": lead.get("partner_id"), "title": {"$regex": lead["lead_id"]}})
        db.notifications.delete_many({"user_id": lead.get("partner_id"), "body": {"$regex": lead["lead_id"]}})
        db.leads.delete_one({"_id": lead["_id"]})


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    for lid in CREATED:
        _cleanup_lead(lid)


@pytest.fixture(scope="module")
def admin():
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Authorization": f"Bearer {admin_token()}"})
    return s


@pytest.fixture(scope="module")
def cust():
    r = requests.post(f"{BASE_URL}/api/auth/login", json=CUST, headers={"User-Agent": UA})
    assert r.status_code == 200, r.text
    tok = r.json().get("token") or r.json().get("access_token")
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Authorization": f"Bearer {tok}"})
    return s


def _new_lead(mobile=None, name=None):
    mobile = mobile or f"9{random.randint(100000000, 999999999)}"
    r = requests.post(f"{BASE_URL}/api/leads/{SLUG}", json={"data": {"name": name or f"TEST_TL {mobile[-4:]}", "mobile": mobile}, "ref": REF}, headers={"User-Agent": UA})
    assert r.status_code == 200, r.text
    lid = r.json()["id"]
    CREATED.append(lid)
    return lid, mobile, r.json()


class TestCustomerDetail:
    def test_owned_lead_in_progress(self, cust):
        lid, mobile, _ = _new_lead()
        r = cust.get(f"{BASE_URL}/api/my-leads/{lid}")
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["mobile"] == mobile and d["customer_name"].startswith("TEST_TL")
        assert d["campaign_type"] == "First Trade" and d["payout"] == 500
        assert d["summary"]["state"] == "in_progress"
        keys = [s["key"] for s in d["steps"]]
        assert keys == ["submitted", "account_opened", "trade_done", "paid"]  # oldest first (top -> bottom)
        assert d["steps"][0]["state"] == "done" and d["steps"][1]["state"] == "current"
        assert any(x["key"] == "mobile" for x in d["details"])
        assert "partner" not in d

    def test_not_owned_404(self, cust):
        other = db.leads.find_one({"partner_id": {"$nin": [None, "6a9d87aa3ee34323c98dfdc2"]}}, {"_id": 1})
        if other:
            assert cust.get(f"{BASE_URL}/api/my-leads/{other['_id']}").status_code == 404
        assert cust.get(f"{BASE_URL}/api/my-leads/notanid").status_code == 404
        assert cust.get(f"{BASE_URL}/api/my-leads/0123456789abcdef01234567").status_code == 404

    def test_unauth(self):
        assert requests.get(f"{BASE_URL}/api/my-leads/0123456789abcdef01234567", headers={"User-Agent": UA}).status_code in (401, 403)

    def test_existing_rejected(self, cust):
        r = cust.get(f"{BASE_URL}/api/my-leads/6aca803aefa8ae1416e7f9f7")
        assert r.status_code == 200
        d = r.json()
        assert d["summary"]["state"] == "rejected"
        assert d["steps"][-1]["key"] == "rejected" and d["steps"][-1]["title"] == "Application rejected"


class TestAdminFlow:
    def test_full_journey_and_fund(self, admin, cust):
        lid, _, _ = _new_lead()
        r = admin.patch(f"{BASE_URL}/api/admin/leads/{lid}", json={"account_status": "account_opened"})
        assert r.status_code == 200, r.text
        j = admin.get(f"{BASE_URL}/api/admin/leads/{lid}/journey").json()
        st = {s["key"]: s for s in j["steps"]}
        assert st["account_opened"]["state"] == "done" and st["account_opened"]["at"]
        assert st["trade_done"]["state"] == "current"
        assert j["summary"]["state"] == "in_progress" and j["summary"]["subtitle"] == "Trade pending"
        assert j["partner"]["ref_code"] == REF and j["partner"]["mobile"]

        # approved before trade_done => NOT success for trade-type
        r = admin.patch(f"{BASE_URL}/api/admin/leads/{lid}", json={"status": "approved"})
        assert r.status_code == 200
        j = admin.get(f"{BASE_URL}/api/admin/leads/{lid}/journey").json()
        assert j["summary"]["state"] == "in_progress", j["summary"]

        r = admin.patch(f"{BASE_URL}/api/admin/leads/{lid}", json={"account_status": "trade_done"})
        assert r.status_code == 200
        lead = db.leads.find_one({"_id": __import__("bson").ObjectId(lid)})
        assert len(lead["status_history"]) == 3
        j = admin.get(f"{BASE_URL}/api/admin/leads/{lid}/journey").json()
        assert j["summary"]["state"] == "success"
        assert all(s["state"] == "done" and s["at"] for s in j["steps"])

        # Fund -> celebrations
        cust.post(f"{BASE_URL}/api/me/celebrations/seen")
        r = admin.post(f"{BASE_URL}/api/admin/leads/{lid}/fund", json={"amount": 123, "note": "TEST_fund"})
        assert r.status_code == 200, r.text
        lead = db.leads.find_one({"_id": __import__("bson").ObjectId(lid)})
        assert lead["status_history"][-1]["event"] == "paid"
        assert db.transactions.find_one({"lead_id": lid, "source": "lead_fund", "amount": 123})
        n = db.notifications.find_one({"user_id": lead["partner_id"], "body": {"$regex": lead["lead_id"]}, "type": "wallet"})
        assert n and "Congratulations" in n["title"] and "₹123" in n["title"]
        c = cust.get(f"{BASE_URL}/api/me/celebrations").json()
        assert any(x["amount"] == 123 and x["lead_ref"] == lead["lead_id"] for x in c), c
        d = cust.get(f"{BASE_URL}/api/my-leads/{lid}").json()
        assert d["paid_total"] == 123 and d["summary"]["state"] == "success"
        assert cust.post(f"{BASE_URL}/api/me/celebrations/seen").json()["ok"] is True
        assert cust.get(f"{BASE_URL}/api/me/celebrations").json() == []

    def test_rejected_lead(self, admin):
        lid, _, _ = _new_lead()
        assert admin.patch(f"{BASE_URL}/api/admin/leads/{lid}", json={"status": "rejected", "reject_reason": "TEST_bad docs"}).status_code == 200
        j = admin.get(f"{BASE_URL}/api/admin/leads/{lid}/journey").json()
        assert j["summary"]["state"] == "rejected" and j["summary"]["subtitle"] == "TEST_bad docs"
        assert j["steps"][-1]["key"] == "rejected" and j["steps"][0]["key"] == "submitted"

    def test_duplicate_lead(self, admin):
        lid, mobile, _ = _new_lead()
        time.sleep(6)  # avoid 5s submit_key dedupe
        lid2, _, resp = _new_lead(mobile=mobile)
        assert lid2 != lid
        j = admin.get(f"{BASE_URL}/api/admin/leads/{lid2}/journey").json()
        assert j["status"] == "duplicate" and j["summary"]["state"] == "duplicate"
        assert [s["key"] for s in j["steps"]] == ["submitted", "duplicate"]
        assert admin.patch(f"{BASE_URL}/api/admin/leads/{lid2}", json={"status": "approved"}).status_code == 400

    def test_journey_404(self, admin):
        assert admin.get(f"{BASE_URL}/api/admin/leads/0123456789abcdef01234567/journey").status_code == 404

    def test_journey_requires_admin(self, cust):
        assert cust.get(f"{BASE_URL}/api/admin/leads/0123456789abcdef01234567/journey").status_code in (401, 403)

    def test_fund_invalid(self, admin):
        lid, _, _ = _new_lead()
        assert admin.post(f"{BASE_URL}/api/admin/leads/{lid}/fund", json={"amount": 0}).status_code == 400


class TestBuildTimelineUnit:
    def test_invest_type_labels(self):
        t = lead_timeline.build_timeline({"status": "pending", "account_status": "account_opened", "created_at": "2026-01-01", "updated_at": "2026-01-02"}, {"campaign_type": "SIP"})
        titles = [s["title"] for s in t["steps"]]
        assert titles == ["Lead submitted", "Account opened", "Investment done", "Payout credited"]
        assert t["summary"]["subtitle"] == "Investment pending"

    def test_account_opening_success_without_trade(self):
        t = lead_timeline.build_timeline({"status": "approved", "account_status": "account_opened", "created_at": "2026-01-01", "updated_at": "2026-01-02"}, {"campaign_type": "Account Opening"})
        assert [s["key"] for s in t["steps"]] == ["submitted", "account_opened", "paid"]
        assert t["summary"]["state"] == "success"

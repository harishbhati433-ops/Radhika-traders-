# Signup optional Transaction PIN (A) + live withdrawal staff alerts (B) — iteration 53
import os, re, sys, time, subprocess, uuid
from datetime import datetime, timezone
import pytest, requests
from dotenv import load_dotenv
from pymongo import MongoClient
from bson import ObjectId

load_dotenv('/app/backend/.env')
load_dotenv('/app/frontend/.env')
sys.path.insert(0, '/app/backend')
from auth_utils import create_access_token  # noqa: E402

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL').rstrip('/')
API = f"{BASE_URL}/api"
db = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
PW = "Test@1234x"
CREATED = {"emails": [], "user_ids": [], "wd_ids": [], "txn_ids": []}


def _mobile():
    return "9" + str(uuid.uuid4().int)[:9]


def _register(email, pin=None, mobile=None):
    body = {"name": "TEST_TxnPin", "email": email, "mobile": mobile or _mobile(), "password": PW, "accepted_terms": True}
    if pin is not None:
        body["transaction_pin"] = pin
    return requests.post(f"{API}/auth/register", json=body, timeout=30)


def _otp(email):
    rec = db.otp_codes.find_one({"email": email, "purpose": "signup", "used": False})
    return rec["code"] if rec else None


def _verify(email):
    r = requests.post(f"{API}/auth/verify-otp", json={"email": email, "code": _otp(email)}, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()["token"]


def _h(tok):
    return {"Authorization": f"Bearer {tok}"}


def _email():
    e = f"test_txnpin_{uuid.uuid4().hex[:8]}@example.com"
    CREATED["emails"].append(e)
    return e


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    for wid in CREATED["wd_ids"]:
        db.withdrawals.delete_one({"_id": ObjectId(wid)})
        db.notifications.delete_many({"link": f"/admin/withdrawals?highlight={wid}"})
    for tid in CREATED["txn_ids"]:
        db.transactions.delete_one({"_id": tid})
    for e in CREATED["emails"]:
        u = db.users.find_one({"email": e})
        if u:
            db.notifications.delete_many({"user_id": str(u["_id"])})
            db.security_logs.delete_many({"user_id": str(u["_id"])})
            db.users.delete_one({"_id": u["_id"]})
        db.otp_codes.delete_many({"email": e})
    for uid in CREATED["user_ids"]:
        db.notifications.delete_many({"user_id": uid})
        db.users.delete_one({"_id": ObjectId(uid)})


# ---- (A) register validation ----
class TestRegisterPinValidation:
    def test_short_pin_rejected(self):
        r = _register(_email(), "123")
        assert r.status_code == 400 and "4–6 digit" in r.json()["detail"]

    def test_non_digit_pin_rejected(self):
        r = _register(_email(), "12ab")
        assert r.status_code == 400

    def test_pin_equal_password_rejected(self):
        body = {"name": "TEST_TxnPin", "email": _email(), "mobile": _mobile(), "password": "654321", "accepted_terms": True, "transaction_pin": "654321"}
        r = requests.post(f"{API}/auth/register", json=body, timeout=30)
        assert r.status_code == 400 and "different" in r.json()["detail"]


# ---- (A) PIN set at signup is usable for withdrawals ----
class TestSignupWithPin:
    def test_pin_signup_flow(self):
        e = _email()
        r = _register(e, "4321")
        assert r.status_code == 200, r.text
        u = db.users.find_one({"email": e})
        assert u.get("txn_password_hash", "").startswith("$2b$")
        assert u.get("txn_set_at_signup") is True
        tok = _verify(e)
        s = requests.get(f"{API}/security/status", headers=_h(tok), timeout=30).json()
        assert s["has_txn_password"] is True
        # without KYC → KYC error (fine); then approve KYC + no balance → PIN must pass
        db.users.update_one({"email": e}, {"$set": {"kyc.status": "verified"}})
        w = requests.post(f"{API}/withdrawals", headers=_h(tok), json={"amount": 100, "method": "UPI", "details": "test@upi", "transaction_password": "4321"}, timeout=30)
        assert "Incorrect transaction password" not in w.text and "set your Transaction Password" not in w.text, w.text
        assert w.status_code == 400 and "Insufficient" in w.text
        # wrong PIN still rejected
        w2 = requests.post(f"{API}/withdrawals", headers=_h(tok), json={"amount": 100, "method": "UPI", "details": "test@upi", "transaction_password": "9999"}, timeout=30)
        assert "Incorrect transaction password" in w2.text


# ---- (A) regression: no PIN at signup ----
class TestSignupWithoutPin:
    def test_no_pin_then_set_later(self):
        e = _email()
        assert _register(e).status_code == 200
        tok = _verify(e)
        assert requests.get(f"{API}/security/status", headers=_h(tok), timeout=30).json()["has_txn_password"] is False
        r = requests.post(f"{API}/security/transaction-password", headers=_h(tok), json={"login_password": PW, "new_password": "8642"}, timeout=30)
        assert r.status_code == 200, r.text
        assert requests.get(f"{API}/security/status", headers=_h(tok), timeout=30).json()["has_txn_password"] is True

    def test_reregister_without_pin_unsets(self):
        e = _email()
        mob = _mobile()
        assert _register(e, "4321", mob).status_code == 200
        assert db.users.find_one({"email": e}).get("txn_password_hash")
        assert _register(e, None, mob).status_code == 200
        u = db.users.find_one({"email": e})
        assert "txn_password_hash" not in u and "txn_set_at_signup" not in u


# ---- (B) withdrawal → in-app notifications for staff ----
class TestWithdrawalAlerts:
    def test_notifications_fanout(self):
        e = _email()
        assert _register(e, "4321").status_code == 200
        tok = _verify(e)
        cust = db.users.find_one({"email": e})
        db.users.update_one({"_id": cust["_id"]}, {"$set": {"kyc.status": "verified"}})
        tid = f"TEST_txn_{uuid.uuid4().hex[:8]}"
        db.transactions.insert_one({"_id": tid, "user_id": str(cust["_id"]), "type": "credit", "amount": 500.0, "status": "completed", "description": "TEST_seed", "created_at": datetime.now(timezone.utc).isoformat()})
        CREATED["txn_ids"].append(tid)
        sfx = uuid.uuid4().hex[:6]
        emp_view = db.users.insert_one({"role": "employee", "username": f"test_emp_view_{sfx}", "name": "TEST_EmpView", "email": f"test_emp_view_{sfx}@example.com",
                                        "permissions": {"withdrawals": "view"}, "created_at": datetime.now(timezone.utc).isoformat()}).inserted_id  # no account_status → active
        emp_none = db.users.insert_one({"role": "employee", "username": f"test_emp_none_{sfx}", "name": "TEST_EmpNone", "email": f"test_emp_none_{sfx}@example.com",
                                        "permissions": {"withdrawals": "none"}, "account_status": "active", "created_at": datetime.now(timezone.utc).isoformat()}).inserted_id
        emp_dis = db.users.insert_one({"role": "employee", "username": f"test_emp_dis_{sfx}", "name": "TEST_EmpDis", "email": f"test_emp_dis_{sfx}@example.com",
                                       "permissions": {"withdrawals": "edit"}, "account_status": "disabled", "created_at": datetime.now(timezone.utc).isoformat()}).inserted_id
        CREATED["user_ids"] += [str(emp_view), str(emp_none), str(emp_dis)]
        w = requests.post(f"{API}/withdrawals", headers=_h(tok), json={"amount": 150, "method": "UPI", "details": "test@upi", "transaction_password": "4321"}, timeout=30)
        assert w.status_code == 200, w.text
        wid = w.json()["id"]
        CREATED["wd_ids"].append(wid)
        link = f"/admin/withdrawals?highlight={wid}"
        docs = []
        for _ in range(20):
            docs = list(db.notifications.find({"link": link}))
            if docs:
                break
            time.sleep(0.5)
        rec = {d["user_id"] for d in docs}
        for a in db.users.find({"role": "admin", "account_status": {"$ne": "deleted"}}):
            assert str(a["_id"]) in rec, "admin missing notification"
        assert str(emp_view) in rec
        assert str(emp_none) not in rec
        assert str(emp_dis) not in rec
        d = docs[0]
        assert d["type"] == "withdrawal" and d["read"] is False and "New withdrawal request ₹150" == d["title"]
        # employee GET /api/notifications lists it
        etok = create_access_token(str(emp_view), f"test_emp_view_{sfx}@example.com", "employee", 0)
        r = requests.get(f"{API}/notifications", headers=_h(etok), timeout=30)
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["unread"] >= 1 and any(i.get("link") == link for i in j["items"])

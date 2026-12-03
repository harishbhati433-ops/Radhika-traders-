# Account deletion feature (Google Play): customer in-app request, public web form, admin approve/reject
import pytest
import requests
from bson import ObjectId
from helpers_deletion import BASE_URL, db, create_customer, customer_token, admin_token, UA

API = f"{BASE_URL}/api"
CREATED_USERS, CREATED_REQS = [], []


@pytest.fixture(scope="module")
def admin_h():
    return {"Authorization": f"Bearer {admin_token()}", "User-Agent": UA}


@pytest.fixture(scope="module")
def cust():
    c = create_customer()
    CREATED_USERS.append(c["id"])
    r = customer_token(c)
    assert r.status_code == 200, r.text
    c["h"] = {"Authorization": f"Bearer {r.json()['token']}", "User-Agent": UA}
    yield c


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    db.account_deletion_requests.delete_many({"user_id": {"$in": CREATED_USERS}})
    for rid in CREATED_REQS:
        db.account_deletion_requests.delete_one({"_id": ObjectId(rid)})
    for uid in CREATED_USERS:
        db.notifications.delete_many({"user_id": uid})
        db.users.delete_one({"_id": ObjectId(uid), "email": {"$regex": "^test_del_"}})


def _find_req(admin_h, **kw):
    rows = requests.get(f"{API}/admin/account-deletions", headers=admin_h).json()
    return [x for x in rows if all(x.get(k) == v for k, v in kw.items())]


# ---- auth guards
def test_requires_auth():
    assert requests.get(f"{API}/account/delete-request").status_code == 401
    assert requests.post(f"{API}/account/delete-request", json={}).status_code == 401
    assert requests.get(f"{API}/admin/account-deletions").status_code == 401


def test_customer_cannot_list_admin(cust):
    assert requests.get(f"{API}/admin/account-deletions", headers=cust["h"]).status_code == 403


# ---- customer in-app flow
def test_get_none_initially(cust):
    r = requests.get(f"{API}/account/delete-request", headers=cust["h"])
    assert r.status_code == 200 and r.json() is None
    assert "no-store" in r.headers.get("cache-control", "")


def test_create_duplicate_cancel_recreate(cust):
    r = requests.post(f"{API}/account/delete-request", headers=cust["h"], json={"reason": "TEST_reason"})
    assert r.status_code == 201, r.text
    d = r.json()
    assert d["status"] == "pending" and d["source"] == "app" and d["matched"] is True and d["reason"] == "TEST_reason"
    g = requests.get(f"{API}/account/delete-request", headers=cust["h"]).json()
    assert g["id"] == d["id"] and g["status"] == "pending"
    assert requests.post(f"{API}/account/delete-request", headers=cust["h"], json={}).status_code == 409
    assert requests.delete(f"{API}/account/delete-request", headers=cust["h"]).status_code == 200
    assert requests.get(f"{API}/account/delete-request", headers=cust["h"]).json() is None
    assert requests.delete(f"{API}/account/delete-request", headers=cust["h"]).status_code == 404
    assert db.account_deletion_requests.find_one({"_id": ObjectId(d["id"])})["status"] == "cancelled"
    r2 = requests.post(f"{API}/account/delete-request", headers=cust["h"], json={"reason": "TEST_again"})
    assert r2.status_code == 201


def test_reason_too_long(cust):
    r = requests.post(f"{API}/account/delete-request", headers=cust["h"], json={"reason": "x" * 501})
    assert r.status_code == 422


def test_admin_cannot_create_own_request(admin_h):
    assert requests.post(f"{API}/account/delete-request", headers=admin_h, json={}).status_code == 403


# ---- public web form
def test_public_invalid_mobile():
    r = requests.post(f"{API}/account/delete-request/public", json={"email": "test_x@example.com", "mobile": "12345abcde"})
    assert r.status_code == 400 and "10-digit" in r.json()["detail"]
    r = requests.post(f"{API}/account/delete-request/public", json={"email": "bademail.com", "mobile": "9876543210"})
    assert r.status_code == 400


def test_public_unmatched(admin_h):
    r = requests.post(f"{API}/account/delete-request/public", json={"email": "TEST_nobody_x1@example.com", "mobile": "+91 90000 11111", "reason": "TEST_web"})
    assert r.status_code == 201 and r.json()["ok"] is True
    rows = _find_req(admin_h, email="test_nobody_x1@example.com", status="pending")
    assert rows and rows[0]["matched"] is False and rows[0]["source"] == "web" and rows[0]["mobile"] == "9000011111"
    for x in rows:
        CREATED_REQS.append(x["id"])
    # approve unmatched -> 400
    ra = requests.post(f"{API}/admin/account-deletions/{rows[0]['id']}/approve", headers=admin_h, json={"note": "x"})
    assert ra.status_code == 400
    # reject needs note
    assert requests.post(f"{API}/admin/account-deletions/{rows[0]['id']}/reject", headers=admin_h, json={"note": "  "}).status_code == 400
    rr = requests.post(f"{API}/admin/account-deletions/{rows[0]['id']}/reject", headers=admin_h, json={"note": "TEST_no account found"})
    assert rr.status_code == 200
    assert _find_req(admin_h, id=rows[0]["id"])[0]["status"] == "rejected"
    # deciding again -> 409
    assert requests.post(f"{API}/admin/account-deletions/{rows[0]['id']}/reject", headers=admin_h, json={"note": "x"}).status_code == 409


def test_public_matched_dedupes_when_pending(cust):
    r = requests.post(f"{API}/account/delete-request/public", json={"email": cust["email"].upper(), "mobile": cust["mobile"]})
    assert r.status_code == 201 and "already pending" in r.json()["message"]


def test_admin_bad_ids(admin_h):
    assert requests.post(f"{API}/admin/account-deletions/notanid/approve", headers=admin_h, json={}).status_code == 404
    assert requests.post(f"{API}/admin/account-deletions/{ObjectId()}/reject", headers=admin_h, json={"note": "x"}).status_code == 404


# ---- admin approve closes account
def test_admin_approve_blocks_login(cust, admin_h):
    rows = _find_req(admin_h, user_id=cust["id"], status="pending")
    assert len(rows) == 1 and rows[0]["matched"]
    r = requests.post(f"{API}/admin/account-deletions/{rows[0]['id']}/approve", headers=admin_h, json={"note": "TEST approve"})
    assert r.status_code == 200 and r.json()["ok"]
    u = db.users.find_one({"_id": ObjectId(cust["id"])})
    assert u["account_status"] == "deleted"
    assert u["kyc"]["pan"] == "" and u["kyc"]["aadhaar"] == "" and u["bank"] == {}
    assert _find_req(admin_h, id=rows[0]["id"])[0]["status"] == "approved"
    # existing session invalidated
    assert requests.get(f"{API}/auth/me", headers=cust["h"]).status_code == 401
    # login blocked
    lr = customer_token(cust)
    assert lr.status_code == 401 and "Invalid email or password" in lr.json()["detail"]
    # re-register with same email blocked
    rr = requests.post(f"{API}/auth/register", json={"name": "x", "email": cust["email"], "mobile": "9111122222", "password": "Test@1234", "accepted_terms": True})
    assert rr.status_code == 400

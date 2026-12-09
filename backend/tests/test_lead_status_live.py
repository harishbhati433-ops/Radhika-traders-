# Lead journey: chronological order, new account statuses (in_progress/account_exists/trade_pending), summary keys, my-leads labels
import sys
import pytest
import requests
sys.path.insert(0, "/app/backend/tests")
from lead_live_seed import BASE_URL, UA, create_customer, make_campaign, make_lead, cleanup, admin_token

CTX = {"leads": [], "campaigns": []}


@pytest.fixture(scope="module", autouse=True)
def seed():
    cust = create_customer()
    CTX["cust_id"] = cust["id"]
    r = requests.post(f"{BASE_URL}/api/auth/login", json={"email": cust["email"], "password": cust["password"]}, headers={"User-Agent": UA})
    assert r.status_code == 200, r.text
    CTX["cust_h"] = {"Authorization": f"Bearer {r.json().get('token') or r.json().get('access_token')}", "User-Agent": UA}
    CTX["admin_h"] = {"Authorization": f"Bearer {admin_token()}", "User-Agent": UA}
    for t in ("Lump Sum", "First Trade", "Account Opening"):
        cid = make_campaign(t)
        CTX["campaigns"].append(cid)
        lid = make_lead(cid, cust)
        CTX["leads"].append(lid)
        CTX[t] = lid
    yield
    cleanup(CTX)


def patch(lid, body):
    return requests.patch(f"{BASE_URL}/api/admin/leads/{lid}", json=body, headers=CTX["admin_h"])


def journey(lid):
    r = requests.get(f"{BASE_URL}/api/admin/leads/{lid}/journey", headers=CTX["admin_h"])
    assert r.status_code == 200, r.text
    return r.json()


def mine(lid):
    r = requests.get(f"{BASE_URL}/api/my-leads/{lid}", headers=CTX["cust_h"])
    assert r.status_code == 200, r.text
    return r.json()


def currents(d):
    return [s for s in d["steps"] if s["state"] == "current"]


# Chronological order on fresh lead
def test_initial_order_oldest_first():
    for d in (journey(CTX["Lump Sum"]), mine(CTX["Lump Sum"])):
        assert d["steps"][0]["key"] == "submitted"
        assert d["steps"][-1]["key"] == "paid"
        assert len(currents(d)) == 1 and currents(d)[0]["key"] == "account_opened"
        assert d["steps"][0]["state"] == "done"


def test_invalid_account_status_400():
    r = patch(CTX["Lump Sum"], {"account_status": "bogus_status"})
    assert r.status_code == 400


# Lump Sum progression in_progress -> account_exists -> trade_pending -> trade_done + approved
def test_lumpsum_progression():
    lid = CTX["Lump Sum"]
    r = patch(lid, {"account_status": "in_progress"})
    assert r.status_code == 200 and r.json()["account_status"] == "in_progress"
    d = journey(lid)
    keys = [s["key"] for s in d["steps"]]
    assert keys[:2] == ["submitted", "in_progress"] and keys[-1] == "paid"
    ip = d["steps"][1]
    assert ip["title"] == "Application in progress" and ip["state"] == "done"
    assert len(currents(d)) == 1 and currents(d)[0]["key"] == "account_opened"
    assert d["summary"]["account_label"] == "In Progress"
    assert mine(lid)["steps"] == d["steps"]

    assert patch(lid, {"account_status": "account_exists"}).status_code == 200
    d = journey(lid)
    acc = next(s for s in d["steps"] if s["key"] == "account_opened")
    assert acc["title"] == "Account already open" and acc["state"] == "done"
    assert any(s["key"] == "in_progress" and s["state"] == "done" for s in d["steps"])
    assert len(currents(d)) == 1 and currents(d)[0]["key"] == "trade_done"
    assert d["summary"]["account_label"] == "Account Already Open"

    assert patch(lid, {"account_status": "trade_pending"}).status_code == 200
    d = mine(lid)
    assert d["summary"]["subtitle"] == "Investment pending", d["summary"]
    assert d["summary"]["account_label"] == "Investment Pending"
    assert len(currents(d)) == 1

    assert patch(lid, {"account_status": "trade_done"}).status_code == 200
    assert patch(lid, {"status": "approved"}).status_code == 200
    d = mine(lid)
    assert d["summary"]["state"] == "success", d["summary"]
    assert currents(d) == []
    assert d["steps"][0]["key"] == "submitted" and d["steps"][-1]["key"] == "paid" and d["steps"][-1]["state"] == "done"
    ats = [s["at"] for s in d["steps"] if s["at"]]
    assert ats == sorted(ats), "steps not chronological"


def test_trade_pending_trade_type():
    lid = CTX["First Trade"]
    assert patch(lid, {"account_status": "account_opened"}).status_code == 200
    assert patch(lid, {"account_status": "trade_pending"}).status_code == 200
    d = journey(lid)
    assert d["summary"]["subtitle"] == "Trade pending"
    assert d["summary"]["account_label"] == "Trade Pending"
    acc = next(s for s in d["steps"] if s["key"] == "account_opened")
    assert acc["title"] == "Account opened"


def test_summary_keys():
    r = requests.get(f"{BASE_URL}/api/admin/leads/summary", headers=CTX["admin_h"])
    assert r.status_code == 200
    s = r.json()
    for k in ("in_progress", "trade_pending", "account_opened", "trade_done", "total"):
        assert k in s and isinstance(s[k], int)
    assert s["trade_pending"] >= 1


def test_my_leads_list_labels():
    r = requests.get(f"{BASE_URL}/api/my-leads", headers=CTX["cust_h"])
    assert r.status_code == 200
    items = {i["id"]: i for i in r.json()}
    assert items[CTX["Lump Sum"]]["campaign_type"] == "Lump Sum"
    assert items[CTX["Lump Sum"]]["account_label"] == "Investment Done"
    assert items[CTX["First Trade"]]["account_label"] == "Trade Pending"
    assert items[CTX["Account Opening"]]["account_label"] == "Not Started"


def test_rejected_from_in_progress():
    lid = CTX["Account Opening"]
    assert patch(lid, {"account_status": "in_progress"}).status_code == 200
    d = mine(lid)
    assert d["summary"]["subtitle"].startswith("Application in progress")
    assert patch(lid, {"account_status": "rejected", "reject_reason": "TEST_reason"}).status_code == 200
    d = mine(lid)
    assert d["summary"]["state"] == "rejected"
    assert d["steps"][-1]["key"] == "rejected" and d["steps"][0]["key"] == "submitted"

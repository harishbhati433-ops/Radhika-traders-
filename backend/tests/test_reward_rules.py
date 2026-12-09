# Reward rules (signup bonus / festival extra bonus) follow admin settings — iteration 48
import sys
import pytest
import requests

sys.path.insert(0, "/app/backend/tests")
from helpers_deletion import BASE_URL, UA, admin_token  # noqa: E402

H = {"User-Agent": UA}


@pytest.fixture(scope="module")
def admin_h():
    t = admin_token()
    assert t
    return {**H, "Authorization": f"Bearer {t}"}


@pytest.fixture(scope="module")
def cust_h():
    r = requests.post(f"{BASE_URL}/api/auth/login", json={"email": "testcust@example.com", "password": "Test@1234"}, headers=H)
    assert r.status_code == 200, r.text
    d = r.json()
    return {**H, "Authorization": f"Bearer {d.get('token') or d.get('access_token')}"}


@pytest.fixture(scope="module", autouse=True)
def original(admin_h):
    r = requests.get(f"{BASE_URL}/api/admin/rewards", headers=admin_h)
    assert r.status_code == 200
    orig = r.json()["settings"]
    print("ORIGINAL", orig)
    yield orig
    rr = requests.put(f"{BASE_URL}/api/admin/rewards/settings", json=orig, headers=admin_h)
    assert rr.status_code == 200
    assert rr.json() == orig


def pub():
    r = requests.get(f"{BASE_URL}/api/settings/public", headers=H)
    assert r.status_code == 200
    return r.json()["reward_rules"]


def test_public_rules_current(original):
    rr = pub()
    assert rr["scratch_percent"] == original["scratch_percent"]
    if original["scratch_enabled"] and original["scratch_mode"] == "percent":
        assert f"{original['scratch_percent']:g}%" in rr["signup_rule_en"]
    assert "first lead" not in rr["signup_rule_en"].lower()
    if not original["extra_bonus_enabled"]:
        assert rr["extra_rule_en"] == "" and rr["extra_rule_hi"] == ""


def test_scratch_percent_change_reflects(admin_h, original):
    r = requests.put(f"{BASE_URL}/api/admin/rewards/settings", json={"scratch_percent": 7, "scratch_mode": "percent", "scratch_enabled": True}, headers=admin_h)
    assert r.status_code == 200 and r.json()["scratch_percent"] == 7
    rr = pub()
    assert "7%" in rr["signup_rule_en"] and "7%" in rr["signup_rule_hi"]
    requests.put(f"{BASE_URL}/api/admin/rewards/settings", json={"scratch_percent": original["scratch_percent"], "scratch_mode": original["scratch_mode"], "scratch_enabled": original["scratch_enabled"]}, headers=admin_h)
    assert f"{original['scratch_percent']:g}%" in pub()["signup_rule_en"] or original["scratch_mode"] != "percent"


def test_mode_fixed_and_range_rules(admin_h, original):
    requests.put(f"{BASE_URL}/api/admin/rewards/settings", json={"scratch_mode": "fixed", "scratch_amount": 33}, headers=admin_h)
    assert "₹33" in pub()["signup_rule_en"]
    requests.put(f"{BASE_URL}/api/admin/rewards/settings", json={"scratch_mode": "range", "scratch_min": 11, "scratch_max": 44}, headers=admin_h)
    assert "₹11–₹44" in pub()["signup_rule_en"]
    requests.put(f"{BASE_URL}/api/admin/rewards/settings", json={"scratch_enabled": False}, headers=admin_h)
    assert "Scratch Card" not in pub()["signup_rule_en"]
    requests.put(f"{BASE_URL}/api/admin/rewards/settings", json={k: original[k] for k in ("scratch_mode", "scratch_amount", "scratch_min", "scratch_max", "scratch_enabled")}, headers=admin_h)


def test_extra_toggle_on_off(admin_h, cust_h):
    r = requests.put(f"{BASE_URL}/api/admin/rewards/settings", json={"extra_bonus_enabled": True}, headers=admin_h)
    assert r.status_code == 200 and r.json()["extra_bonus_enabled"] is True
    d = requests.get(f"{BASE_URL}/api/scratch-cards", headers=cust_h).json()
    assert d["rules"]["extra_bonus_enabled"] is True and d["rules"]["extra_rule_hi"] and d["rules"]["extra_rule_en"]
    assert pub()["extra_rule_en"]
    r = requests.put(f"{BASE_URL}/api/admin/rewards/settings", json={"extra_bonus_enabled": False}, headers=admin_h)
    assert r.json()["extra_bonus_enabled"] is False
    d = requests.get(f"{BASE_URL}/api/scratch-cards", headers=cust_h).json()
    assert d["rules"]["extra_bonus_enabled"] is False and d["rules"]["extra_rule_hi"] == ""
    assert pub()["extra_rule_en"] == ""


def test_scratch_cards_regression(cust_h):
    r = requests.get(f"{BASE_URL}/api/scratch-cards", headers=cust_h)
    assert r.status_code == 200
    d = r.json()
    assert isinstance(d["cards"], list)
    assert set(d["bonus"]) >= {"total", "released", "remaining"}
    print("CARDS", [(c["id"], c.get("kind"), c["status"], c["amount"]) for c in d["cards"]], d["bonus"])
    for c in d["cards"]:
        assert "user_id" not in c and "_id" not in c


def test_validation(admin_h):
    assert requests.put(f"{BASE_URL}/api/admin/rewards/settings", json={"scratch_percent": 150}, headers=admin_h).status_code == 400
    assert requests.put(f"{BASE_URL}/api/admin/rewards/settings", json={"scratch_mode": "bogus"}, headers=admin_h).status_code == 400


def test_customer_cannot_change_settings(cust_h):
    assert requests.put(f"{BASE_URL}/api/admin/rewards/settings", json={"extra_bonus_enabled": True}, headers=cust_h).status_code in (401, 403)

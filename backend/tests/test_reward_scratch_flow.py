# Scratch flow regression on a throwaway TEST_ customer (bonus card + festival extra card) — iteration 48
import sys
import time
import pytest
import requests
from bson import ObjectId

sys.path.insert(0, "/app/backend/tests")
from helpers_deletion import BASE_URL, UA, db, create_customer, customer_token  # noqa: E402


@pytest.fixture(scope="module")
def tc():
    c = create_customer()
    uid = c["id"]
    ts = time.strftime("%Y-%m-%dT%H:%M:%S+00:00")
    db.transactions.insert_one({"user_id": uid, "amount": 50.0, "type": "bonus", "status": "locked", "source": "signup_bonus", "description": "TEST_ bonus", "created_at": ts})
    lid1, lid2 = str(ObjectId()), str(ObjectId())
    b = db.scratch_cards.insert_one({"user_id": uid, "lead_id": lid1, "kind": "bonus", "lead_ref": "TEST_LD1", "campaign_name": "TEST", "amount": 5.0, "status": "issued", "active": True, "created_at": ts}).inserted_id
    e = db.scratch_cards.insert_one({"user_id": uid, "lead_id": lid2, "kind": "extra", "lead_ref": "TEST_LD2", "campaign_name": "TEST", "amount": 10.0, "status": "issued", "active": True, "created_at": ts}).inserted_id
    tok = customer_token(c).json()
    c["h"] = {"User-Agent": UA, "Authorization": f"Bearer {tok.get('token') or tok.get('access_token')}"}
    c["bonus_card"], c["extra_card"] = str(b), str(e)
    yield c
    db.scratch_cards.delete_many({"_id": {"$in": [b, e]}})
    db.transactions.delete_many({"user_id": uid})
    db.users.delete_one({"_id": ObjectId(uid)})


def test_cards_listed(tc):
    d = requests.get(f"{BASE_URL}/api/scratch-cards", headers=tc["h"]).json()
    kinds = {c["id"]: c["kind"] for c in d["cards"]}
    assert kinds == {tc["bonus_card"]: "bonus", tc["extra_card"]: "extra"}
    assert d["bonus"]["total"] == 50 and d["bonus"]["remaining"] == 50
    assert "rules" in d and d["rules"]["signup_rule_en"]


def test_scratch_bonus(tc):
    r = requests.post(f"{BASE_URL}/api/scratch-cards/{tc['bonus_card']}/scratch", headers=tc["h"])
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["amount"] == 5 and d["bonus"]["released"] == 5 and d["bonus"]["remaining"] == 45
    r2 = requests.post(f"{BASE_URL}/api/scratch-cards/{tc['bonus_card']}/scratch", headers=tc["h"])
    assert r2.status_code == 400


def test_scratch_extra(tc):
    r = requests.post(f"{BASE_URL}/api/scratch-cards/{tc['extra_card']}/scratch", headers=tc["h"])
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["kind"] == "extra" and d["amount"] == 10 and d["bonus"]["remaining"] == 45
    assert d["wallet"]["balance"] >= 15

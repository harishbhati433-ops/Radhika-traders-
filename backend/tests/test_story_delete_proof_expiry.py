# Iteration 52: campaign-story deletion (no resurrection until campaign edit), manual story delete media cleanup, payment-proof 60-day expiry cron
import io
import os
import sys
import time
from datetime import datetime, timedelta, timezone

import pytest
import requests
from bson import ObjectId

sys.path.insert(0, os.path.dirname(__file__))
from helpers_deletion import BASE_URL, UA, admin_token, db  # noqa: E402

CRON_SECRET = os.environ["WEBHOOK_CRON_SECRET"]
STATE = {"campaigns": [], "stories": [], "withdrawals": [], "files": []}


@pytest.fixture(scope="module")
def admin():
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {admin_token()}", "User-Agent": UA})
    return s


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    for cid in STATE["campaigns"]:
        db.stories.delete_many({"kind": "campaign", "campaign_id": cid})
        db.campaigns.delete_one({"_id": ObjectId(cid)})
    for sid in STATE["stories"]:
        db.stories.delete_one({"_id": ObjectId(sid)})
    for wid in STATE["withdrawals"]:
        db.withdrawals.delete_one({"_id": wid})


def _png():
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", (64, 64), (10, 120, 200)).save(b, "PNG")
    return b.getvalue()


def _camp_story(admin, cid):
    d = admin.get(f"{BASE_URL}/api/admin/stories").json()
    return next((s for s in d["campaign"] if s.get("campaign_id") == cid), None)


# ---- campaign story delete & no resurrection ----
class TestCampaignStoryDelete:
    def test_create_test_campaign_gets_story(self, admin):
        r = admin.post(f"{BASE_URL}/api/campaigns", json={"offer_name": f"TEST_StoryDel_{int(time.time())}", "company": "TEST Co", "status": "live", "payout_amount": 100})
        assert r.status_code in (200, 201), r.text
        cid = r.json()["id"]
        STATE["campaigns"].append(cid)
        s = _camp_story(admin, cid)
        assert s is not None, "campaign story not auto-created"
        STATE["camp_story"] = s["id"]

    def test_delete_campaign_story(self, admin):
        sid = STATE["camp_story"]
        r = admin.delete(f"{BASE_URL}/api/admin/stories/{sid}")
        assert r.status_code == 200 and r.json() == {"ok": True}, r.text
        assert db.stories.find_one({"_id": ObjectId(sid)}) is None
        c = db.campaigns.find_one({"_id": ObjectId(STATE["campaigns"][0])})
        assert c.get("story_removed_at")

    def test_not_recreated_on_forced_sync(self, admin):
        assert _camp_story(admin, STATE["campaigns"][0]) is None
        time.sleep(1)
        assert _camp_story(admin, STATE["campaigns"][0]) is None
        assert db.stories.count_documents({"kind": "campaign", "campaign_id": STATE["campaigns"][0]}) == 0

    def test_status_toggle_paths(self, admin):
        # toggling offer bumps updated_at too — record whether it resurrects (informational)
        pass

    def test_edit_campaign_resurrects_story(self, admin):
        cid = STATE["campaigns"][0]
        cur = admin.get(f"{BASE_URL}/api/campaigns/{cid}").json()
        body = {k: cur.get(k) for k in ("offer_name", "company", "payout_amount", "status") if cur.get(k) is not None}
        body["description"] = "TEST edited"
        r = admin.put(f"{BASE_URL}/api/campaigns/{cid}", json=body)
        assert r.status_code == 200, r.text
        s = _camp_story(admin, cid)
        assert s is not None, "story should reappear after campaign edit/save"
        assert s["visible"] is True


# ---- manual story delete removes media ----
class TestManualStoryDelete:
    def test_manual_delete_media(self, admin):
        up = admin.post(f"{BASE_URL}/api/admin/stories/upload", files={"file": ("a.png", _png(), "image/png")})
        assert up.status_code == 200, up.text
        u = up.json()
        assert requests.get(f"{BASE_URL}{u['url']}", headers={"User-Agent": UA}).status_code == 200
        r = admin.post(f"{BASE_URL}/api/admin/stories", json={"title": "TEST_delmedia", "media_type": "image", "media_path": u["path"], "media_url": u["url"], "auto_expire": False})
        assert r.status_code == 201, r.text
        sid = r.json()["id"]
        STATE["stories"].append(sid)
        d = admin.delete(f"{BASE_URL}/api/admin/stories/{sid}")
        assert d.status_code == 200 and d.json()["ok"] is True
        assert db.stories.find_one({"_id": ObjectId(sid)}) is None
        f = db.files.find_one({"storage_path": u["path"]})
        assert f and f.get("is_deleted") is True
        assert requests.get(f"{BASE_URL}{u['url']}", headers={"User-Agent": UA}).status_code == 404

    def test_delete_missing_404(self, admin):
        assert admin.delete(f"{BASE_URL}/api/admin/stories/{ObjectId()}").status_code == 404
        assert admin.delete(f"{BASE_URL}/api/admin/stories/notanid").status_code == 404


# ---- payment proof expiry ----
class TestProofExpiry:
    def _mk(self, admin, days):
        up = admin.post(f"{BASE_URL}/api/upload", files={"file": ("p.png", _png(), "image/png")})
        assert up.status_code == 200, up.text
        url = up.json()["url"]
        wid = f"TEST_wd_{days}_{int(time.time()*1000)}"
        paid = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        db.withdrawals.insert_one({"_id": wid, "user_id": "TEST_none", "amount": 100, "status": "paid", "paid_at": paid, "proof_url": url, "utr": "TESTUTR", "created_at": paid})
        STATE["withdrawals"].append(wid)
        return wid, url

    def test_cron_unauthorized(self):
        assert requests.post(f"{BASE_URL}/api/cron/stories-cleanup").status_code == 401
        assert requests.post(f"{BASE_URL}/api/cron/stories-cleanup", headers={"Authorization": "Bearer wrong"}).status_code == 401

    def test_cron_expires_old_proof_only(self, admin):
        old_id, old_url = self._mk(admin, 70)
        new_id, new_url = self._mk(admin, 5)
        r = requests.post(f"{BASE_URL}/api/cron/stories-cleanup", headers={"Authorization": f"Bearer {CRON_SECRET}"})
        assert r.status_code == 202, r.text
        time.sleep(6)
        o = db.withdrawals.find_one({"_id": old_id})
        n = db.withdrawals.find_one({"_id": new_id})
        assert o["proof_url"] == "" and o.get("proof_expired_at")
        assert o["utr"] == "TESTUTR"
        assert requests.get(f"{BASE_URL}{old_url}", headers={"User-Agent": UA}).status_code == 404
        assert n["proof_url"] == new_url and not n.get("proof_expired_at")
        assert requests.get(f"{BASE_URL}{new_url}", headers={"User-Agent": UA}).status_code == 200

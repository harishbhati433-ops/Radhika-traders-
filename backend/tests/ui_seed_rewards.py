# Setup/teardown a TEST_ UI customer with issued bonus+extra scratch cards. usage: python ui_seed_rewards.py create|delete <uid>
import sys, time
from bson import ObjectId
sys.path.insert(0, "/app/backend/tests")
from helpers_deletion import db, create_customer, hash_password  # noqa: E402

if sys.argv[1] == "create":
    c = create_customer()
    uid = c["id"]
    db.users.update_one({"_id": ObjectId(uid)}, {"$set": {"app_lock": {"pin_hash": hash_password("2468"), "enabled": False, "failures": 0, "locked_until": ""}}})
    ts = time.strftime("%Y-%m-%dT%H:%M:%S+00:00")
    db.transactions.insert_one({"user_id": uid, "amount": 50.0, "type": "bonus", "status": "locked", "source": "signup_bonus", "signup_bonus_for": uid, "description": "TEST_ bonus", "created_at": ts})
    for k, a in (("bonus", 5.0), ("extra", 10.0)):
        db.scratch_cards.insert_one({"user_id": uid, "lead_id": str(ObjectId()), "kind": k, "lead_ref": f"TEST_{k}", "campaign_name": "TEST", "amount": a, "status": "issued", "active": True, "created_at": ts})
    print(uid, c["email"])
else:
    uid = sys.argv[2]
    print(db.scratch_cards.delete_many({"user_id": uid}).deleted_count, db.transactions.delete_many({"user_id": uid}).deleted_count, db.users.delete_one({"_id": ObjectId(uid)}).deleted_count)

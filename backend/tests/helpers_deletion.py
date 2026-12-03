# Helpers for account deletion tests: create verified TEST_ customers in DB, admin JWT via 2FA bypass
import os, sys, random, hashlib, time
import requests
from pymongo import MongoClient
from dotenv import load_dotenv

sys.path.insert(0, "/app/backend")
load_dotenv("/app/backend/.env")
from auth_utils import hash_password  # noqa: E402

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL") or open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split()[0]
BASE_URL = BASE_URL.rstrip("/")
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
ADMIN_EMAIL, ADMIN_PW = "bhatiharish276@gmail.com", "Radhika@2023"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"


def create_customer(password="Test@1234"):
    n = random.randint(10000000, 99999999)
    email = f"test_del_{n}@example.com"
    mobile = f"97{n}"
    doc = {"name": f"TEST_Del {n}", "email": email, "mobile": mobile, "address": "", "password_hash": hash_password(password),
           "role": "customer", "email_verified": True, "referral_code": f"RTDEL{n % 100000:05d}", "kyc": {"status": "verified", "pan": "ABCDE1234F", "aadhaar": "123412341234"},
           "bank": {"account_number": "1234567890", "ifsc": "SBIN0000001"}, "wallet": {"balance": 0, "total_earnings": 0},
           "created_at": time.strftime("%Y-%m-%dT%H:%M:%S+00:00")}
    uid = str(db.users.insert_one(doc).inserted_id)
    return {"id": uid, "email": email, "mobile": mobile, "password": password}


def customer_token(c):
    r = requests.post(f"{BASE_URL}/api/auth/login", json={"email": c["email"], "password": c["password"]}, headers={"User-Agent": UA})
    return r


def admin_token():
    s = {"User-Agent": UA}
    r = requests.post(f"{BASE_URL}/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PW, "portal": "admin"}, headers=s)
    d = r.json()
    if d.get("token") or d.get("access_token"):
        return d.get("token") or d.get("access_token")
    assert d.get("two_factor_required"), d
    db.otp_codes.update_one({"email": ADMIN_EMAIL, "purpose": "admin_2fa", "used": False},
                            {"$set": {"code_hash": hashlib.sha256(b"123456").hexdigest(), "tries": 0}})
    r = requests.post(f"{BASE_URL}/api/auth/login/verify-2fa", json={"email": ADMIN_EMAIL, "password": ADMIN_PW, "portal": "admin", "code": "123456", "remember_device": False}, headers=s)
    d = r.json()
    return d.get("token") or d.get("access_token")


if __name__ == "__main__":
    t = admin_token()
    open("/tmp/admin_jwt", "w").write(t)
    print("admin token ok", bool(t))

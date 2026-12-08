# Prepare UI test for lead timeline: 2 TEST_ leads referred by testcust (one funded), tokens -> /tmp/tl_ctx.json
import json, random, requests, sys
sys.path.insert(0, "/app/backend/tests")
from helpers_deletion import BASE_URL, admin_token, UA

def lead():
    m = f"9{random.randint(100000000, 999999999)}"
    r = requests.post(f"{BASE_URL}/api/leads/axis-mutual-fund-sip", json={"data": {"name": f"TEST_UI {m[-4:]}", "mobile": m}, "ref": "RTA12499"}, headers={"User-Agent": UA})
    return r.json()["id"], m

at = admin_token()
ah = {"Authorization": f"Bearer {at}", "User-Agent": UA}
cr = requests.post(f"{BASE_URL}/api/auth/login", json={"email": "testcust@example.com", "password": "Test@1234"}, headers={"User-Agent": UA}).json()
ch = {"Authorization": f"Bearer {cr['token']}", "User-Agent": UA}
requests.post(f"{BASE_URL}/api/me/celebrations/seen", headers=ch)
funded, fm = lead()
for b in ({"account_status": "account_opened"}, {"account_status": "trade_done"}, {"status": "approved"}):
    requests.patch(f"{BASE_URL}/api/admin/leads/{funded}", json=b, headers=ah)
print("fund", requests.post(f"{BASE_URL}/api/admin/leads/{funded}/fund", json={"amount": 77, "note": "TEST_ui"}, headers=ah).status_code)
pending, pm = lead()
me = requests.get(f"{BASE_URL}/api/auth/me", headers=ah).json()
ctx = {"funded": funded, "funded_mobile": fm, "pending": pending, "pending_mobile": pm, "cust_token": cr["token"], "cust_id": cr["user"]["id"],
       "admin_token": at, "admin_id": me.get("id") or me.get("user", {}).get("id")}
json.dump(ctx, open("/tmp/tl_ctx.json", "w"))
print(json.dumps(ctx)[:400])

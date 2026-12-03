# Prepare UI test: create TEST_ customer, set app-lock PIN, write tokens to /tmp/ui_ctx.json
import json, requests
from helpers_deletion import BASE_URL, create_customer, customer_token, admin_token, UA

c = create_customer()
t = customer_token(c).json()
c["token"], c["user_id"] = t["token"], t["user"]["id"]
h = {"Authorization": f"Bearer {c['token']}", "User-Agent": UA}
print("pin set", requests.post(f"{BASE_URL}/api/app-lock/pin/set", headers=h, json={"pin": "2468"}).status_code)
at = admin_token()
ah = {"Authorization": f"Bearer {at}", "User-Agent": UA}
me = requests.get(f"{BASE_URL}/api/auth/me", headers=ah).json()
ctx = {"cust": c, "admin_token": at, "admin_id": me.get("id") or me.get("user", {}).get("id")}
json.dump(ctx, open("/tmp/ui_ctx.json", "w"))
print(json.dumps({"email": c["email"], "id": c["id"], "admin_id": ctx["admin_id"]}))

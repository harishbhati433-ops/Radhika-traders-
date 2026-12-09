# Prep/cleanup for admin withdrawals mobile layout UI test (iteration 54)
import os, sys, hashlib, json, requests
from datetime import datetime, timezone
from pymongo import MongoClient
from dotenv import load_dotenv
load_dotenv('/app/backend/.env')
load_dotenv('/app/frontend/.env')
db = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
BASE = os.environ['REACT_APP_BACKEND_URL'].rstrip('/') + '/api'
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
STATE = '/tmp/wd_mobile_state.json'

if sys.argv[1] == 'prep':
    now = datetime.now(timezone.utc).isoformat()
    r = db.withdrawals.insert_one({
        'user_id': 'TEST_nouser', 'user_name': 'TEST_Mobile Customer', 'user_email': 'test_wdmobile@example.com',
        'user_mobile': '9000000001', 'amount': 552.0, 'method': 'Bank',
        'details': '50100999988887', 'payout_info': {'account_holder': 'TEST_Mobile Customer', 'bank_account': '50100999988887',
        'ifsc': 'FDRL0001234', 'upi': '', 'upi_qr_url': '', 'bank_name': 'Federal Bank', 'branch': 'SRI GANGANAGAR', 'pan': ''},
        'status': 'pending', 'admin_note': '', 'created_at': now, 'updated_at': now})
    s = requests.Session(); s.headers['User-Agent'] = UA
    s.post(f"{BASE}/auth/login", json={'email': 'bhatiharish276@gmail.com', 'password': 'Radhika@2023', 'portal': 'admin'})
    db.otp_codes.update_many({'email': 'bhatiharish276@gmail.com', 'purpose': 'admin_2fa', 'used': False},
                             {'$set': {'code_hash': hashlib.sha256(b'123456').hexdigest(), 'tries': 0}})
    v = s.post(f"{BASE}/auth/login/verify-2fa", json={'email': 'bhatiharish276@gmail.com', 'password': 'Radhika@2023', 'portal': 'admin', 'code': '123456', 'remember_device': True}).json()
    st = {'wid': str(r.inserted_id), 'trusted': v.get('trusted_device'), 'token': v.get('token') or v.get('access_token')}
    json.dump(st, open(STATE, 'w')); print(st['wid'], bool(st['trusted']))
else:
    from bson import ObjectId
    st = json.load(open(STATE))
    print('wd del', db.withdrawals.delete_one({'_id': ObjectId(st['wid'])}).deleted_count)
    if st.get('trusted'):
        th = hashlib.sha256(st['trusted'].encode()).hexdigest()
        print('td del', db.admin_trusted_devices.delete_many({'token_hash': th}).deleted_count)

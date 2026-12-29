import concurrent.futures,hashlib,os,secrets,tempfile,time,unittest
from fastapi.testclient import TestClient
from studio import db,auth
from studio.api import app,limits,challenges
class TestStudio(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        os.environ["SQLITE_PATH"]=self.tmp.name+"/test.db"
        os.environ["RETRY_BASE_SECONDS"]="0"
        os.environ["ENABLE_TEST_FAILURE"]="1"
        os.environ["AUTH_IP_LIMIT"]="1000"
        limits.clear();challenges.clear()
        db.initialize()
        self.client=TestClient(app)
        self.pa=secrets.token_urlsafe(24);self.pb=secrets.token_urlsafe(24)
        self.a=db.register("a@example.test",auth.hash_password(self.pa))
        self.b=db.register("b@example.test",auth.hash_password(self.pb))
        self.h={"Authorization":"Bearer "+auth.login("a@example.test",self.pa)}
        self.other={"Authorization":"Bearer "+auth.login("b@example.test",self.pb)}
    def tearDown(self):self.client.close();self.tmp.cleanup()
    def post(self,key="synthetic-key-1",prompt="Fictional product"):
        return self.client.post("/api/generate",headers=self.h|{"Idempotency-Key":key},json={"prompt":prompt})
    def test_async_idempotency_and_capture(self):
        r=self.post();self.assertEqual(r.status_code,202);j=r.json()["job_id"]
        self.assertEqual(self.post().json()["job_id"],j)
        self.assertEqual(db.account(self.a),{"balance":100,"reserved":1,"available":99})
        q=db.claim();self.assertEqual(q["id"],j)
        self.assertTrue(db.complete(q,True,"{}"))
        self.assertFalse(db.complete(q,True,"{}"))
        self.assertEqual(db.account(self.a),{"balance":99,"reserved":0,"available":99})
        self.assertEqual(self.client.get("/api/jobs/"+j,headers=self.h).json()["status"],"succeeded")
        self.assertEqual(self.client.get("/api/jobs/"+j+"/download",headers=self.h).status_code,200)
    def test_failed_retries_release(self):
        j=self.post().json()["job_id"]
        for n in range(1,4):
            q=db.claim();self.assertEqual(q["attempt"],n);db.complete(q,False,error="synthetic")
        self.assertEqual(db.lookup(self.a,j)["status"],"failed")
        self.assertEqual(db.account(self.a)["balance"],100);self.assertEqual(db.account(self.a)["reserved"],0)
    def test_expired_leases_and_stale_worker(self):
        j=self.post().json()["job_id"];old=db.claim()
        with db.tx() as c:db.sql(c,"UPDATE jobs SET lease=? WHERE id=?",(time.time()-1,j))
        self.assertEqual(db.reconcile(),1);new=db.claim()
        self.assertFalse(db.complete(old,True,"{}"));self.assertTrue(db.complete(new,True,"{}"))
        self.assertEqual(db.account(self.a)["balance"],99)
    def test_abandoned_queued_release(self):
        j=self.post().json()["job_id"]
        with db.tx() as c:db.sql(c,"UPDATE jobs SET created=? WHERE id=?",(time.time()-7200,j))
        self.assertEqual(db.reconcile(),1);self.assertEqual(db.lookup(self.a,j)["status"],"failed");self.assertEqual(db.account(self.a)["reserved"],0)
    def test_cross_user_and_admin_denial(self):
        j=self.post().json()["job_id"];q=db.claim();db.complete(q,True,"{}")
        self.assertEqual(self.client.get("/api/jobs/"+j,headers=self.other).status_code,404)
        self.assertEqual(self.client.get("/api/jobs/"+j+"/download",headers=self.other).status_code,404)
        self.assertEqual(self.client.get("/api/admin/stats",headers=self.other).status_code,403)
        self.assertEqual(self.client.get("/api/jobs/"+j).status_code,401)
        self.assertEqual(self.client.get("/api/jobs",headers=self.other).json()["jobs"],[])
    def test_concurrent_idempotency(self):
        with concurrent.futures.ThreadPoolExecutor(max_workers=20) as pool:
            results=list(pool.map(lambda i:db.submit(self.a,"concurrent-key","fiction","req-"+str(i)),range(30)))
        self.assertEqual(len({j for j,_ in results}),1);self.assertEqual(sum(created for _,created in results),1)
        self.assertEqual(db.account(self.a)["reserved"],1)
    def test_credit_overdraft_and_conflict(self):
        with db.tx() as c:db.sql(c,"UPDATE accounts SET balance=1 WHERE owner=?",(self.a,))
        self.assertEqual(self.post().status_code,202)
        self.assertEqual(self.post(prompt="different").status_code,409)
        self.assertEqual(self.post(key="different-key").status_code,409)
    def test_registration_challenge_and_session_revocation(self):
        c=self.client.get("/api/challenge").json()["challenge"]
        proof=next(i for i in range(10000000) if hashlib.sha256(f"{c}:{i}".encode()).hexdigest().startswith("000"))
        body={"email":"fiction@example.test","password":secrets.token_urlsafe(24),"challenge":c,"proof":proof}
        self.assertEqual(self.client.post("/api/register",json=body).status_code,201)
        self.assertEqual(self.client.post("/api/register",json=body).status_code,403)
        self.assertEqual(self.client.post("/api/logout",headers=self.h).status_code,200)
        self.assertEqual(self.client.get("/api/me",headers=self.h).status_code,401)
    def test_rate_limit_and_validation(self):
        os.environ["GENERATE_USER_LIMIT"]="2"
        try:
            self.assertEqual(self.post().status_code,202)
            self.assertEqual(self.post(key="second-key").status_code,202)
            self.assertEqual(self.post(key="third-key").status_code,429)
        finally:os.environ.pop("GENERATE_USER_LIMIT",None)
        self.assertEqual(self.post(key="bad").status_code,400)
        self.assertEqual(self.client.get("/.env").status_code,403)
        self.assertEqual(self.client.post("/api/generate",headers=self.h,json={"prompt":"x"*17000}).status_code,413)
    def test_no_secret_in_browser_assets(self):
        js=self.client.get("/app.js").text
        self.assertIn('const API_BASE = "/api"',js)
        for secret in ["postgresql://","API_DB_PASSWORD","OBSERVER_DB_PASSWORD","TEST_FAILURE","localhost:8000"]:self.assertNotIn(secret,js)
        self.assertIn("default-src 'self'",self.client.get("/").headers["content-security-policy"])
if __name__=="__main__":unittest.main()

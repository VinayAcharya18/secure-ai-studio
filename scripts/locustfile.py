"""Owned demo only: 50 Locust users, one simultaneous job each.
Credentials are ephemeral, passed in an uncommitted JSON file. No real systems.
"""
import json,os
from collections import deque
from gevent.event import Event
from gevent.lock import Semaphore
from locust import HttpUser,task
from locust.exception import StopUser
users=deque(json.load(open(os.environ["LOAD_ACCOUNTS"])))
barrier=Event()
mutex=Semaphore()
arrived=0
expected_count=int(os.getenv("LOCUST_USERS","50"))
expected_status=int(os.getenv("EXPECT_STATUS","202"))
class JobUser(HttpUser):
    def on_start(self):
        self.client.trust_env=False
        global arrived
        with mutex:
            if not users:raise StopUser()
            self.account=users.popleft()
            arrived+=1
            if arrived==expected_count:barrier.set()
    @task
    def create_one_job(self):
        if not barrier.wait(timeout=15):raise StopUser()
        with self.client.post("/api/generate",json={"prompt":"Fictional demo product"},headers={"Authorization":"Bearer "+self.account["token"],"Idempotency-Key":self.account["key"]},name="POST /api/generate",catch_response=True,timeout=30) as resp:
            try:
                if resp.status_code!=expected_status or not resp.json().get("job_id"):resp.failure("Unexpected job response")
            except Exception:resp.failure("Invalid or missing JSON")
        raise StopUser()

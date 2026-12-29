"""Additional real worker failure and active-queue evidence."""
import concurrent.futures,json,time
from evaluate import stack,seed,headers,API,MON,EV,screen,drain,db,httpx
with stack("extended",2):
    users=seed(12)
    with httpx.Client(trust_env=False,timeout=10) as c:
        def submit(i):
            return c.post(API+"/api/generate",headers=headers(users[i],"extended-"+str(i)),json={"prompt":"TEST_FAILURE" if i==0 else "Fictional product"})
        with concurrent.futures.ThreadPoolExecutor(max_workers=12) as p:r=list(p.map(submit,range(12)))
        assert all(x.status_code==202 for x in r)
        j=r[0].json()["job_id"]
        for _ in range(20):
            s=c.get(MON+"/state").json()
            if s["metrics"].get("queued",0)>0 and s["metrics"].get("running",0)>0:break
            time.sleep(.2)
        else:raise AssertionError("Active queue not sampled")
        screen(MON,"active-queue.png")
        final=drain()
        row=c.get(API+"/api/jobs/"+j,headers=headers(users[0])).json();balance=db.account(users[0][0])
        assert row["status"]=="failed" and row["attempt"]==3 and balance=={"balance":100,"reserved":0,"available":100}
        assert final["succeeded"]==11 and final["failed"]==1
        result={"submitted":12,"final":final,"failure_job":row,"failed_job_credits":balance,"active_queue_captured":True}
        (EV/"extended-worker-test.json").write_text(json.dumps(result,indent=2))
        print(json.dumps(result,indent=2))

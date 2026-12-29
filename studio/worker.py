import concurrent.futures,json,os,random,signal,time,socket
from studio import db
def log(event,**kw):print(json.dumps({"ts":time.time(),"service":"worker","event":event,**kw}),flush=True)
def process(j):
    log("started",job_id=j["id"],request_id=j["request_id"],attempt=j["attempt"])
    time.sleep(random.uniform(float(os.getenv("SIM_MIN_SECONDS","30")),float(os.getenv("SIM_MAX_SECONDS","90"))))
    # This explicit fictional test input simulates retryable errors.
    failure=os.getenv("ENABLE_TEST_FAILURE","0")=="1" and j["prompt"]=="TEST_FAILURE"
    result=json.dumps({"kind":"simulated-video-manifest","job_id":j["id"],"message":"Fictional generated artifact (no actual video or external AI service)."})
    done=db.complete(j,not failure,result=None if failure else result,error="Simulated generation failure" if failure else None)
    log("processed",job_id=j["id"],request_id=j["request_id"],attempt=j["attempt"],accepted=done,success=not failure)
def main():
    db.initialize()
    worker=socket.gethostname()+"-"+db.uid()[:8]
    concurrency=int(os.getenv("WORKER_CONCURRENCY","4")); pending=set(); running=True
    def stop(*_):
        nonlocal running
        running=False
    signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
    with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as pool:
        while running:
            try:
                db.heartbeat(worker); n=db.reconcile()
                if n:log("reconciled",count=n)
                for f in list(pending):
                    if f.done():
                        pending.remove(f)
                        try:f.result()
                        except Exception as e:log("processing_error",type=type(e).__name__)
                while len(pending)<concurrency:
                    j=db.claim()
                    if not j:break
                    pending.add(pool.submit(process,j))
                time.sleep(.5)
            except Exception as e:
                log("loop_error",type=type(e).__name__);time.sleep(2)
if __name__=="__main__":main()

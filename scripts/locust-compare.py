"""Run a measured Locust before/after comparison on our own disposable SQLite demo.
Requires Locust, httpx and the project's local dependencies.
"""
import csv,json,os,subprocess,sys,tempfile,threading,time
from pathlib import Path
from evaluate import stack,seed,db,baseline,API,BASE,EV,drain
def compare(name,synchronous):
    with stack("locust-"+name,seconds=.5):
        accounts=seed(50)
        with tempfile.TemporaryDirectory() as temp:
            file=Path(temp)/"accounts.json";file.write_text(json.dumps([{"token":u[1],"key":f"locust-{i:03}"} for i,u in enumerate(accounts)]));file.chmod(0o600)
            samples=[];stop=threading.Event();start=time.monotonic()
            def sample():
                while not stop.is_set():
                    samples.append({"elapsed":round(time.monotonic()-start,3),**db.stats()});time.sleep(.1)
            t=threading.Thread(target=sample,daemon=True);t.start()
            env=os.environ|{"LOAD_ACCOUNTS":str(file),"LOCUST_USERS":"50","EXPECT_STATUS":"200" if synchronous else "202"}
            prefix=str(EV/("locust-"+name))
            try:
                with baseline():
                    cmd=[sys.executable,"-m","locust","-f",str(Path(__file__).parent/"locustfile.py"),"--headless","-u","50","-r","50","--run-time","20s","--stop-timeout","30","--host",BASE if synchronous else API,"--csv",prefix,"--only-summary"]
                    at=time.monotonic()
                    with (EV/("locust-"+name+"-run.log")).open("w") as f:proc=subprocess.run(cmd,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=65)
                    final=drain()
                    with open(prefix+"_stats.csv") as f:rows=list(csv.DictReader(f))
                    row=next(r for r in rows if r["Name"]=="Aggregated")
                    result={"name":name,"locust_exit_code":proc.returncode,"stats":row,"peak_queue":max(x["queued"] for x in samples),"peak_running":max(x["running"] for x in samples),"final":final,"queue_samples":samples}
                    assert proc.returncode==0 and int(row["Request Count"])==50 and int(row["Failure Count"])==0 and final["succeeded"]==50,result
                    return result
            finally:stop.set();t.join()
if __name__=="__main__":
    data={"engine":"Locust 2.48.0","duration":"20 seconds per phase; 50 virtual users with barrier; 0.5-second simulated worker delay","environment":"Linux, SQLite WAL, 4 worker threads, separate API and worker processes, owned loopback; intentionally synchronous comparison wrapper"}
    for name,sync in [("baseline",True),("hardened",False)]:
        print("Running",name,flush=True);data[name]=compare(name,sync);print("PASS",name,data[name]["stats"],flush=True)
        (EV/"locust-comparison.json").write_text(json.dumps(data,indent=2))

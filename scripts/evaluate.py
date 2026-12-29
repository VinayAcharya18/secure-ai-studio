"""Repeatable, loopback-only evaluation; accelerated timing deliberately separate from normal demo."""
import concurrent.futures, contextlib, hashlib, json, os, pathlib, platform, secrets, statistics, subprocess, sys, tempfile, threading, time, urllib.request
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from studio import db,auth
ROOT=Path(__file__).resolve().parents[1];EV=ROOT/"docs/evidence";EV.mkdir(exist_ok=True)
API="http://127.0.0.1:18700";MON="http://127.0.0.1:18701";BASE="http://127.0.0.1:18702"
def wait(url,timeout=20):
    end=time.monotonic()+timeout
    while time.monotonic()<end:
        try:
            if httpx.get(url,timeout=1,trust_env=False).status_code==200:return
        except Exception:pass
        time.sleep(.2)
    raise RuntimeError("Service unavailable: "+url)
@contextlib.contextmanager
def stack(name,seconds=.5):
    with tempfile.TemporaryDirectory() as temp:
        env=os.environ|{"SQLITE_PATH":temp+"/studio.db","SIM_MIN_SECONDS":str(seconds),"SIM_MAX_SECONDS":str(seconds),"RETRY_BASE_SECONDS":"0.1","ENABLE_TEST_FAILURE":"1","WORKER_CONCURRENCY":"4","API_IP_LIMIT":"120","AUTH_IP_LIMIT":"100","API_URL":API,"EDGE_URL":API,"MONITOR_PORT":"18701","MONITOR_INTERVAL":"1"}
        os.environ["SQLITE_PATH"]=env["SQLITE_PATH"];db.initialize()
        ps=[];files=[]
        try:
            for service,args in [("api",[sys.executable,"-m","uvicorn","studio.api:app","--host","127.0.0.1","--port","18700","--no-access-log"]),("worker",[sys.executable,"-m","studio.worker"]),("monitor",[sys.executable,"-m","studio.monitor"])]:
                f=(EV/f"{name}-{service}.log").open("w");files.append(f);ps.append(subprocess.Popen(args,cwd=ROOT,env=env,stdout=f,stderr=subprocess.STDOUT))
            wait(API+"/api/health");wait(MON+"/state")
            yield
        finally:
            for p in ps:p.terminate()
            for p in ps:
                try:p.wait(timeout=10)
                except subprocess.TimeoutExpired:p.kill();p.wait()
            for f in files:f.close()
def seed(n):
    # Synthetic test-only sessions, never written to report or committed.
    result=[]
    for i in range(n):
        owner=db.register(f"synthetic-{i}-{secrets.token_hex(4)}@example.test",auth.hash_password(secrets.token_urlsafe(32)))
        token=secrets.token_urlsafe(32)
        with db.tx(owner) as c:db.sql(c,"INSERT INTO sessions(token_hash,owner,expires) VALUES(?,?,?)",(auth.token_hash(token),owner,time.time()+3600))
        result.append((owner,token))
    return result
def headers(user,key=None):
    h={"Authorization":"Bearer "+user[1]}
    if key:h["Idempotency-Key"]=key
    return h
def percent(vals,p):return round(sorted(vals)[min(len(vals)-1,max(0,int(len(vals)*p+.999)-1))],2)
def drain():
    end=time.monotonic()+90
    while time.monotonic()<end:
        s=db.stats()
        if s["queued"]+s["running"]==0:return s
        time.sleep(.2)
    raise RuntimeError("Queue failed to drain")
def screen(url,name):
    # Browser screenshot if a real Chromium executable is installed. Otherwise preserve raw live state
    # and render a clearly labeled visual snapshot (not a browser screenshot).
    state=httpx.get(url+"/state",trust_env=False).json()
    name=Path(name)
    (EV/(name.stem+"-state.json")).write_text(json.dumps(state,indent=2))
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser=p.chromium.launch(headless=True,executable_path=os.getenv("CHROMIUM_PATH","/usr/bin/chromium"),args=["--no-sandbox"])
            page=browser.new_page(viewport={"width":1280,"height":1000},device_scale_factor=1)
            page.goto(url);page.wait_for_timeout(1800);page.screenshot(path=str(EV/name),full_page=True);browser.close()
    except Exception as exc:
        print("Browser capture unavailable:",type(exc).__name__,"; rendering live-state snapshot",flush=True)
        from PIL import Image,ImageDraw,ImageFont
        im=Image.new("RGB",(1280,920),"#101827");d=ImageDraw.Draw(im)
        def font(size,bold=False):return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans"+("-Bold" if bold else "")+".ttf",size)
        def text(x,y,value,size=20,color="#e2e8f0",bold=False):d.text((x,y),str(value),font=font(size,bold),fill=color)
        text(38,30,"STUDIO / LIVE OPERATIONS",32,bold=True);text(38,76,"Rendered snapshot from captured live /state JSON — not a browser screenshot",17,"#a5b4c8")
        text(38,112,"FRONTEND HEALTHY" if state["probe"] else "FRONTEND PROBE FAILED",22,"#48d6a4" if state["probe"] else "#ff8585",True)
        m=state["metrics"];fields=[("requests","Total requests"),("request_rate","Requests / sec"),("error_rate","5xx / sec"),("latency_ms","Mean latency (ms)"),("queued","Queued jobs"),("running","Running jobs"),("failed","Failed jobs"),("workers","Healthy workers"),("succeeded","Succeeded jobs"),("oldest","Oldest queue age (s)"),("denial_rate","Denied / sec"),("rate_limited_rate","Rate limited / sec")]
        for i,(key,label) in enumerate(fields):
            x=38+(i%4)*305;y=164+(i//4)*112
            d.rounded_rectangle((x,y,x+290,y+98),12,fill="#1b2637",outline="#334155")
            text(x+15,y+12,label,17,"#b3c0d3");text(x+15,y+44,round(m[key],2) if key in m else "—",29,bold=True)
        text(38,520,"Active alerts",24,bold=True)
        if not state["alerts"]:text(38,560,"No active alerts",20,"#48d6a4")
        for i,a in enumerate(state["alerts"]):
            y=560+i*58
            d.rounded_rectangle((38,y,145,y+38),6,fill="#602d38");text(47,y+8,a["state"],17,"#ffb4b4",True);text(165,y+3,a["name"],19,bold=True);text(165,y+28,a["detail"],15,"#a5b4c8")
        text(38,880,"Source: monitor /state  •  "+time.strftime("%Y-%m-%d %H:%M:%S UTC",time.gmtime(state["updated"])),16,"#a5b4c8")
        im.save(EV/(name.stem+"-snapshot.png"))
class Baseline(BaseHTTPRequestHandler):
    """Isolated comparison only: synchronous waiting and deliberately missing read/rate controls.
    Only runs against synthetic loopback fixtures; never shipped in Docker image."""
    def do_POST(self):
        try:
            body=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            h={"Authorization":self.headers["Authorization"],"Idempotency-Key":self.headers["Idempotency-Key"]}
            r=httpx.post(API+"/api/generate",headers=h,json=body,timeout=15,trust_env=False)
            if r.status_code!=202:self.respond(r.status_code,r.json());return
            job=r.json()["job_id"];owner=auth.authenticate(h["Authorization"][7:])["id"]
            while True:
                status=db.lookup(owner,job)["status"]
                if status in ("succeeded","failed"):break
                time.sleep(.05)
            self.respond(200,{"job_id":job,"status":status})
        except (BrokenPipeError,ConnectionResetError):pass
    def do_GET(self):
        if self.path.startswith("/baseline/job/"):
            j=self.path.split("/")[-1]
            with db.tx(write=False) as c:r=db.sql(c,"SELECT id,status,result FROM jobs WHERE id=?",(j,)).fetchone()
            self.respond(200,dict(r)) if r else self.respond(404,{})
        elif self.path=="/baseline/content":self.respond(200,{"content":"fictional fixture"})
        else:self.respond(404,{})
    def respond(self,status,body):
        b=json.dumps(body).encode();self.send_response(status);self.send_header("Content-Type","application/json");self.end_headers();self.wfile.write(b)
    def log_message(self,*args):pass
@contextlib.contextmanager
def baseline():
    class BaselineServer(ThreadingHTTPServer):request_queue_size=128
    server=BaselineServer(("127.0.0.1",18702),Baseline)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:yield
    finally:server.shutdown();server.server_close();thread.join()
def load(name,synchronous):
    with stack(name):
        users=seed(50);samples=[];stop=threading.Event()
        def sample():
            while not stop.is_set():
                samples.append({"elapsed":round(time.monotonic()-start,2),**db.stats()});time.sleep(.1)
        # share a thread-safe HTTP client; barrier ensures 50 simultaneous arrivals
        barrier=threading.Barrier(50);url=(BASE if synchronous else API)+"/api/generate"
        def request(i):
            barrier.wait();at=time.monotonic()
            try:
                r=client.post(url,headers=headers(users[i],f"load-key-{i:03}"),json={"prompt":"Fictional demo product"},timeout=20)
                return {"status":r.status_code,"ms":round((time.monotonic()-at)*1000,3)}
            except httpx.HTTPError:return {"status":"client_error","ms":round((time.monotonic()-at)*1000,3)}
        with baseline(),httpx.Client(trust_env=False,limits=httpx.Limits(max_connections=60,max_keepalive_connections=60)) as client:
            start=time.monotonic();t=threading.Thread(target=sample,daemon=True);t.start()
            with concurrent.futures.ThreadPoolExecutor(max_workers=50) as pool:responses=list(pool.map(request,range(50)))
            response_elapsed=time.monotonic()-start
            if not synchronous:
                try:screen(MON,"live-dashboard.png")
                except Exception as exc:print("Screenshot error",type(exc).__name__)
            final=drain();drain_elapsed=time.monotonic()-start;stop.set();t.join()
        ok=sum(r["status"] in (200,202) for r in responses);l=[r["ms"] for r in responses]
        return {"profile":name,"clients":50,"accepted_responses":ok,"failed_responses":50-ok,"response_wall_seconds":round(response_elapsed,3),"http_throughput_responses_per_second":round(50/response_elapsed,2),"mean_ms":round(statistics.mean(l),2),"p50_ms":percent(l,.5),"p95_ms":percent(l,.95),"max_ms":round(max(l),2),"peak_queue":max(x["queued"] for x in samples),"peak_running":max(x["running"] for x in samples),"drain_seconds":round(drain_elapsed,2),"final":final,"responses":responses,"queue_samples":samples}
def security():
    with stack("security"):
        u,v=seed(2)
        with baseline(),httpx.Client(timeout=10,trust_env=False) as c:
            r=c.post(API+"/api/generate",headers=headers(u,"security-job-1"),json={"prompt":"fictional"});j=r.json()["job_id"];drain()
            baseline_read=c.get(BASE+"/baseline/job/"+j,headers=headers(v)).status_code
            secure_read=c.get(API+"/api/jobs/"+j,headers=headers(v)).status_code
            secure_download=c.get(API+"/api/jobs/"+j+"/download",headers=headers(v)).status_code
            owner_download=c.get(API+"/api/jobs/"+j+"/download",headers=headers(u)).status_code
            admin=c.get(API+"/api/admin/stats",headers=headers(v)).status_code
            unauth=c.get(API+"/api/jobs/"+j).status_code
            source=c.get(API+"/app.js").text
            # 130 requests, sequential, bounded to local synthetic service; no bypass attempts.
            before=[c.get(BASE+"/baseline/content").status_code for _ in range(130)]
            after=[c.get(API+"/api/jobs",headers=headers(v)).status_code for _ in range(130)]
            result={"baseline_cross_user_status":baseline_read,"hardened_cross_user_status":secure_read,"hardened_cross_user_download":secure_download,"owner_download":owner_download,"non_admin_status":admin,"unauthenticated_status":unauth,"baseline_scrape_status_counts":{str(x):before.count(x) for x in set(before)},"hardened_scrape_status_counts":{str(x):after.count(x) for x in set(after)},"public_bundle_secret_markers":{marker:marker in source for marker in ("postgresql://","API_DB_PASSWORD","OBSERVER_DB_PASSWORD","localhost:8000","TEST_FAILURE")},"challenge_required":c.post(API+"/api/register",json={"email":"bot@example.test","password":secrets.token_urlsafe(20),"challenge":"0"*32,"proof":0}).status_code}
            assert baseline_read==200 and secure_read==404 and secure_download==404 and owner_download==200 and admin==403 and unauth==401 and 429 in after and not any(result["public_bundle_secret_markers"].values()) and result["challenge_required"]==403,result
            # Simulate given fictional bad frontend deployment, then restore exact bytes.
            script=ROOT/"web/app.js";original=script.read_bytes()
            try:
                script.write_bytes(original.replace(b'const API_BASE = "/api"',b'const API_BASE = "http://localhost:8000/api"'))
                started=time.monotonic()
                while time.monotonic()-started<10:
                    s=c.get(MON+"/state").json()
                    if any(a["name"]=="FrontendGenerationJourneyBroken" for a in s["alerts"]):break
                    time.sleep(.2)
                else:raise AssertionError("Frontend alert not observed")
                result["frontend_alert_seconds"]=round(time.monotonic()-started,2)
                result["alert_state"]=s
                screen(MON,"alert-firing.png")
            finally:script.write_bytes(original)
            for _ in range(30):
                if c.get(MON+"/state").json()["probe"]:break
                time.sleep(.2)
            else:raise AssertionError("Probe failed to recover")
            result["probe_recovered"]=True
        return result
def normal():
    with stack("normal-30s",30):
        with httpx.Client(timeout=10,trust_env=False) as c:
            user=seed(1)[0];at=time.monotonic()
            r=c.post(API+"/api/generate",headers=headers(user,"normal-job-01"),json={"prompt":"Fictional 30-second generation"});accept=time.monotonic()-at
            assert r.status_code==202
            j=r.json()["job_id"];initial=c.get(API+"/api/jobs/"+j,headers=headers(user)).json()["status"]
            balance_before=db.account(user[0]);final=drain();elapsed=time.monotonic()-at
            row=c.get(API+"/api/jobs/"+j,headers=headers(user)).json()
            assert row["status"]=="succeeded" and db.account(user[0])["balance"]==99 and elapsed>=30
            return {"http_accept_ms":round(accept*1000,2),"initial_status":initial,"completion_seconds":round(elapsed,2),"credits_during":balance_before,"credits_after":db.account(user[0]),"final":final}
if __name__=="__main__":
    out={"environment":{"python":sys.version,"platform":platform.platform(),"cpu_count":os.cpu_count(),"database":"SQLite WAL, temporary DB per phase","api":"FastAPI/Uvicorn loopback","worker":"separate Python process, 4 threads","load_duration":"0.5s simulated work; separate 30s normal test","load_runner":"Python httpx, 50 threads with barrier (k6 not installed)","monitor_sample_seconds":1}}
    if len(sys.argv)>1 and (EV/"evaluation.json").exists():out=json.loads((EV/"evaluation.json").read_text())
    for name,fn in [("baseline",lambda:load("baseline",True)),("hardened",lambda:load("hardened",False)),("security",security),("normal",normal)]:
        if len(sys.argv)>1 and name not in sys.argv[1:]:continue
        print("Running",name,flush=True);out[name]=fn();(EV/"evaluation.json").write_text(json.dumps(out,indent=2))
        print("Completed",name,flush=True)

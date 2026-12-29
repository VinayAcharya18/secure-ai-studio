import collections,contextlib, hashlib, json, os, re, secrets, threading,time,uuid
from pathlib import Path
from fastapi import FastAPI,HTTPException,Request,Depends,Header
from fastapi.responses import JSONResponse,PlainTextResponse,FileResponse,Response
from pydantic import BaseModel,Field
from studio import db,auth

@contextlib.asynccontextmanager
async def lifespan(app):
    db.initialize()
    yield
app=FastAPI(title="Secure AI Studio",docs_url=None,redoc_url=None,openapi_url=None,lifespan=lifespan)
web=Path(__file__).resolve().parent.parent/"web"
metrics=collections.Counter(); buckets=collections.Counter(); timing=collections.Counter(); mutex=threading.Lock()
limits={}; challenges={}; BLOCK_WINDOW=10
def log(event,**kw):print(json.dumps({"ts":time.time(),"service":"api","event":event,**kw}),flush=True)
def guard(key,max_count):
    t=time.monotonic()
    with mutex:
        if len(limits)>10000:
            for k,v in list(limits.items()):
                if not v or t-v[-1]>BLOCK_WINDOW:del limits[k]
        if key not in limits and len(limits)>=10000:return False
        q=limits.setdefault(key,collections.deque())
        while q and t-q[0]>BLOCK_WINDOW:q.popleft()
        if len(q)>=max_count:return False
        q.append(t);return True

@app.middleware("http")
async def trace(req,call_next):
    start=time.monotonic(); rid=str(uuid.uuid4());req.state.rid=rid
    path=req.url.path
    route="jobs_id" if path.startswith("/api/jobs/") else path if path in ("/","/app.js","/style.css","/api/register","/api/challenge","/api/login","/api/generate","/api/jobs","/api/me","/api/admin/stats","/api/health","/api/logout","/metrics") else "other"
    # Defense in depth: reject suspicious path and oversized declared body. Edge buffers/caps body.
    length=req.headers.get("content-length","0")
    bad=not length.isdigit() or int(length)>16384
    if bad:resp=JSONResponse({"detail":"Request too large"},413)
    elif any(x in path.lower() for x in ("../","<script","/.env","/wp-admin","/.git")):resp=JSONResponse({"detail":"Blocked"},403)
    elif path!="/metrics" and not guard("ip:"+(req.client.host if req.client else "unknown")+":"+route, int(os.getenv("API_IP_LIMIT","120")) if route not in ("/api/login","/api/register") else int(os.getenv("AUTH_IP_LIMIT","12"))):
        resp=JSONResponse({"detail":"Rate limit exceeded"},429,headers={"Retry-After":"10"})
    else:
        try:resp=await call_next(req)
        except Exception:
            log("internal_error",request_id=rid,route=route)
            resp=JSONResponse({"detail":"Internal error"},500)
    elapsed=time.monotonic()-start
    resp.headers.update({"X-Request-ID":rid,"X-Content-Type-Options":"nosniff","Referrer-Policy":"no-referrer","X-Frame-Options":"DENY","Content-Security-Policy":"default-src 'self'; script-src 'self'; style-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'","Cache-Control":"no-store"})
    if path!="/metrics":
        with mutex:
            metrics[(route,resp.status_code)]+=1
            timing["count"]+=1;timing["sum"]+=elapsed
            for b in [.05,.1,.25,.5,1,2,5,30,90,float("inf")]:
                if elapsed<=b:buckets[b]+=1
        log("request",request_id=rid,route=route,status=resp.status_code,duration_ms=round(elapsed*1000,2))
    return resp
class Credentials(BaseModel):
    email:str=Field(min_length=5,max_length=150)
    password:str=Field(min_length=12,max_length=128)
class Registration(Credentials):
    challenge:str=Field(min_length=32,max_length=64)
    proof:int=Field(ge=0,le=10000000)
class Generate(BaseModel):
    prompt:str=Field(min_length=1,max_length=500)
def bearer(authorization:str=Header(default="")):
    if not authorization.startswith("Bearer ") or len(authorization)>150:raise HTTPException(401,"Authentication required")
    token=authorization[7:];user=auth.authenticate(token)
    if not user:raise HTTPException(401,"Invalid or expired session")
    return user
@app.get("/")
def index():return FileResponse(web/"index.html")
@app.get("/app.js")
def javascript():return FileResponse(web/"app.js",media_type="text/javascript")
@app.get("/style.css")
def css():return FileResponse(web/"style.css",media_type="text/css")
@app.get("/api/health")
def health():
    try:
        with db.tx(write=False) as c: db.sql(c,"SELECT 1")
    except Exception:raise HTTPException(503,"Database unavailable")
    return {"status":"ok"}
@app.get("/api/challenge")
def challenge():
    token=secrets.token_hex(16)
    with mutex:
        for k,v in list(challenges.items()):
            if v<time.monotonic():del challenges[k]
        if len(challenges)>=2000:raise HTTPException(429,"Challenge capacity reached")
        challenges[token]=time.monotonic()+120
    return {"challenge":token,"difficulty":3,"expires_in":120}
@app.post("/api/register",status_code=201)
def register(body:Registration):
    with mutex:
        expiry=challenges.pop(body.challenge,0)
    if expiry<time.monotonic() or not hashlib.sha256(f"{body.challenge}:{body.proof}".encode()).hexdigest().startswith("000"):
        raise HTTPException(403,"Invalid or expired bot challenge")
    email=body.email.strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",email):raise HTTPException(422,"Invalid email")
    try:db.register(email,auth.hash_password(body.password))
    except Exception as exc:
        if "unique" in str(exc).lower() or "duplicate" in str(exc).lower():raise HTTPException(409,"Account already exists")
        raise
    return {"message":"Account created"}
@app.post("/api/login")
def login(body:Credentials):
    token=auth.login(body.email.strip().lower(),body.password)
    if not token:raise HTTPException(401,"Invalid credentials")
    return {"access_token":token,"token_type":"bearer","expires_in":3600}
@app.post("/api/logout")
def logout(authorization:str=Header(default=""),user=Depends(bearer)):
    auth.logout(authorization[7:]);return {"message":"Signed out"}
@app.get("/api/me")
def me(user=Depends(bearer)):return {"email":user["email"],"role":user["role"],**db.account(user["id"])}
@app.post("/api/generate",status_code=202)
def generate(body:Generate,request:Request,user=Depends(bearer),idempotency_key:str=Header(default="")):
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,100}",idempotency_key):raise HTTPException(400,"Valid Idempotency-Key required")
    if not body.prompt.strip():raise HTTPException(422,"Prompt cannot be blank")
    if not guard("user-generate:"+user["id"],int(os.getenv("GENERATE_USER_LIMIT","6"))):raise HTTPException(429,"Generation rate limit")
    try:j,created=db.submit(user["id"],idempotency_key,body.prompt,request.state.rid)
    except ValueError as e:raise HTTPException(409,str(e))
    log("job_accepted",request_id=request.state.rid,job_id=j,new=created)
    return {"job_id":j,"status_url":"/api/jobs/"+j,"created":created}
@app.get("/api/jobs")
def jobs(user=Depends(bearer)):return {"jobs":db.list_jobs(user["id"])}
@app.get("/api/jobs/{job_id}")
def job(job_id:str,user=Depends(bearer)):
    row=db.lookup(user["id"],job_id)
    if not row:raise HTTPException(404,"Job not found")
    row.pop("result");return row
@app.get("/api/jobs/{job_id}/download")
def download(job_id:str,user=Depends(bearer)):
    row=db.lookup(user["id"],job_id)
    if not row or row["status"]!="succeeded":raise HTTPException(404,"Artifact not found")
    return Response(row["result"],media_type="application/json",headers={"Content-Disposition":"attachment; filename=simulation.json"})
@app.get("/api/admin/stats")
def admin(user=Depends(bearer)):
    if user["role"]!="admin":raise HTTPException(403,"Admin required")
    return db.stats()
@app.get("/metrics",response_class=PlainTextResponse)
def prometheus():
    s=db.stats()
    lines=[]
    with mutex:
        lines+=['# TYPE studio_http_requests_total counter']+[f'studio_http_requests_total{{route="{r}",status="{status}"}} {v}' for (r,status),v in metrics.items()]
        lines+=['# TYPE studio_http_duration_seconds histogram']+[f'studio_http_duration_seconds_bucket{{le="{"+Inf" if b==float("inf") else b}"}} {buckets[b]}' for b in [.05,.1,.25,.5,1,2,5,30,90,float("inf")]]
        lines+=[f'studio_http_duration_seconds_sum {timing["sum"]}',f'studio_http_duration_seconds_count {timing["count"]}']
    lines+=['# TYPE studio_jobs gauge']+[f'studio_jobs{{status="{k}"}} {s[k]}' for k in ("queued","running","succeeded","failed")]
    lines += [f'studio_workers {s["workers"]}',f'studio_queue_oldest_seconds {s["oldest_seconds"]}']
    return "\n".join(lines)+"\n"

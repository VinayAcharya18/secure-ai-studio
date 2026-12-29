"""Isolated Linux non-container PostgreSQL 16 and browser verification. Use pgserver, psycopg[binary], httpx and Playwright; CHROMIUM_PATH selects browser. No real data or remote systems."""
import os,subprocess,sys,tempfile,time,secrets,json,pathlib,shutil,urllib.parse
from pathlib import Path
import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo
import httpx
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
EV=ROOT/'docs/evidence';EV.mkdir(exist_ok=True)
import pgserver
BIN=Path(pgserver.__file__).resolve().parent / 'pginstall/bin'
os.environ["PYTHONPATH"]=os.environ.get("PYTHONPATH","")+os.pathsep+str(ROOT)
PORT=18710
API="http://127.0.0.1:18711"
MON="http://127.0.0.1:18712"
def run(args,**kw):
  return subprocess.run(args,check=True,text=True,**kw)
def wait(url):
  for i in range(80):
    try:
      if httpx.get(url,trust_env=False,timeout=1).status_code==200:return
    except:pass
    time.sleep(.2)
  raise RuntimeError("Service failed to start "+url)
def result(name,value):
  print(name,value,flush=True)
  findings[name]=value
def start_service(command,env,log):
  f=(EV/log).open("w");p=subprocess.Popen(command,env=env,cwd=ROOT,stdout=f,stderr=subprocess.STDOUT);procs.append((p,f));return p
def role_env(role,secret):
  return "postgresql://"+role+":"+secret+"@127.0.0.1:"+str(PORT)+"/studio"
findings={};procs=[]
with tempfile.TemporaryDirectory(prefix="studio-pg-") as temp:
  d=Path(temp);pgdata=d/"db";pw=secrets.token_hex(24);pwfile=d/"pw";pwfile.write_text(pw);pwfile.chmod(0o600)
  run([str(BIN/"initdb"),"-D",str(pgdata),"-U","studio_owner","--auth-local=trust","--auth-host=scram-sha-256","--pwfile="+str(pwfile),"-E","UTF8"],stdout=subprocess.DEVNULL)
  pwfile.unlink()
  try:
    run([str(BIN/"pg_ctl"),"-D",str(pgdata),"-o",f"-h 127.0.0.1 -p {PORT} -c unix_socket_directories=''","-l",str(d/"postgres.log"),"-w","start"],stdout=subprocess.DEVNULL)
  except Exception:
    print((d/"postgres.log").read_text(),flush=True)
    raise
  try:
    superdsn="postgresql://studio_owner:"+pw+"@127.0.0.1:"+str(PORT)+"/postgres"
    with psycopg.connect(superdsn,autocommit=True) as c:
      c.execute("CREATE DATABASE studio")
      result("postgres_version",c.execute("SELECT version()").fetchone()[0])
    passwords={role:secrets.token_hex(24) for role in ("studio_api","studio_worker","studio_observer")}
    # Run actual role-init script against real DB, change only file mount location.
    script=(ROOT/"db/init.sh").read_text().replace("/schema.sql",str(ROOT/"db/schema.sql"))
    sh=d/"init.sh";sh.write_text(script)
    env=os.environ|{"PATH":str(BIN)+":"+os.environ["PATH"],"PGHOST":"127.0.0.1","PGPORT":str(PORT),"PGPASSWORD":pw,"POSTGRES_USER":"studio_owner","POSTGRES_DB":"studio","API_DB_PASSWORD":passwords["studio_api"],"WORKER_DB_PASSWORD":passwords["studio_worker"],"OBSERVER_DB_PASSWORD":passwords["studio_observer"]}
    with (EV/"recheck-pg-init.log").open("w") as f:run(["sh",str(sh)],env=env,stdout=f,stderr=subprocess.STDOUT)
    result("actual_schema_and_role_init","PASS")
    api_env=os.environ|{"DATABASE_URL":role_env("studio_api",passwords["studio_api"]),"OBSERVER_DATABASE_URL":role_env("studio_observer",passwords["studio_observer"]),"API_IP_LIMIT":"1000","AUTH_IP_LIMIT":"100"}
    worker_env=os.environ|{"DATABASE_URL":role_env("studio_worker",passwords["studio_worker"]),"SIM_MIN_SECONDS":"1","SIM_MAX_SECONDS":"1","RETRY_BASE_SECONDS":"0.1","ENABLE_TEST_FAILURE":"1","WORKER_CONCURRENCY":"4"}
    monitor_env=os.environ|{"API_URL":API,"EDGE_URL":API,"MONITOR_PORT":"18712","MONITOR_INTERVAL":"1"}
    start_service([sys.executable,"-m","uvicorn","studio.api:app","--host","127.0.0.1","--port","18711","--no-access-log"],api_env,"recheck-pg-api.log")
    start_service([sys.executable,"-m","studio.worker"],worker_env,"recheck-pg-worker.log")
    start_service([sys.executable,"-m","studio.monitor"],monitor_env,"recheck-pg-monitor.log")
    wait(API+"/api/health");wait(MON+"/state")
    p=run([sys.executable,str(ROOT/"scripts/postgres-check.py")],env=api_env,capture_output=True)
    (EV/"recheck-postgres-check.log").write_text(p.stdout+p.stderr)
    result("postgres_script",p.stdout.strip())
    # Test actual role grants (not merely owner filter) and no admin insertion.
    dsn=role_env("studio_api",passwords["studio_api"])
    with psycopg.connect(dsn) as c:
      for name,stmt in [("api_cannot_insert_admin","INSERT INTO users(id,email,password,role) VALUES ('fake','test@example.test','fake','admin')"),("api_cannot_read_heartbeats","SELECT * FROM heartbeats"),("api_cannot_update_job","UPDATE jobs SET status='failed'")]:
        try:c.execute(stmt);raise AssertionError(name+" unexpectedly permitted")
        except psycopg.errors.InsufficientPrivilege:c.rollback();result(name,"PASS")
    with psycopg.connect(role_env("studio_observer",passwords["studio_observer"])) as c:
      try:c.execute("SELECT prompt FROM jobs");raise AssertionError("Observer unexpectedly allowed")
      except psycopg.errors.InsufficientPrivilege:c.rollback();result("observer_cannot_read_prompt","PASS")
    with psycopg.connect(role_env("studio_worker",passwords["studio_worker"])) as c:
      try:c.execute("SELECT password FROM users");raise AssertionError("Worker unexpectedly allowed")
      except psycopg.errors.InsufficientPrivilege:c.rollback();result("worker_cannot_read_passwords","PASS")
    # Test actual browser flow; tokens never captured in screenshots or logs.
    with sync_playwright() as p:
      browser=p.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH","/usr/bin/chromium"),headless=True,args=["--no-sandbox","--disable-dev-shm-usage","--single-process"])
      page=browser.new_page(viewport={"width":1280,"height":900},device_scale_factor=1)
      errors=[];page.on("pageerror",lambda err:errors.append(str(err)))
      routes=[];page.on("response",lambda response:routes.append({"url":urllib.parse.urlsplit(response.url).path,"status":response.status}))
      page.goto(API)
      page.locator("#email").fill("browser-review@example.test")
      page.locator("#password").fill(secrets.token_urlsafe(24))
      page.locator("#register").click()
      page.locator("#workspace").wait_for(state="visible",timeout=20000)
      page.locator("#prompt").fill("Fictional product demo verified via browser")
      page.locator("#generate button").click()
      page.get_by_text("Job accepted:",exact=False).wait_for(timeout=10000)
      page.get_by_role("button",name="Refresh").click()
      page.get_by_text("succeeded",exact=True).wait_for(timeout=20000)
      page.screenshot(path=str(EV/"recheck-browser-app.png"),full_page=True)
      with page.expect_download() as download:page.get_by_role("button",name="Download").click()
      assert download.value.suggested_filename=="simulation.json"
      path=download.value.path()
      assert json.loads(path.read_text())["kind"]=="simulated-video-manifest"
      page.locator("#logout").click()
      page.locator("#auth").wait_for(state="visible");assert not errors,errors
      result("browser_signup_signin_generate_download_logout","PASS")
      # Actual browser screenshot of running monitoring dashboard.
      page.goto(MON);page.get_by_text("FRONTEND HEALTHY",exact=False).wait_for(timeout=15000);page.wait_for_timeout(1600)
      page.screenshot(path=str(EV/"recheck-live-monitor-browser.png"),full_page=True)
      src=ROOT/"web/app.js";contents=src.read_bytes()
      try:
        src.write_bytes(contents.replace(b'const API_BASE = "/api"',b'const API_BASE = "http://localhost:8000/api"'))
        start=time.monotonic()
        page.get_by_text("FrontendGenerationJourneyBroken",exact=True).wait_for(timeout=15000)
        result("actual_browser_alert_delay_seconds",round(time.monotonic()-start,2))
        page.screenshot(path=str(EV/"recheck-alert-browser.png"),full_page=True)
        (EV/"recheck-alert-state.json").write_text(json.dumps(httpx.get(MON+"/state",trust_env=False).json(),indent=2))
      finally:src.write_bytes(contents)
      page.get_by_text("FRONTEND HEALTHY",exact=False).wait_for(timeout=15000)
      result("alert_recovered_after_restore","PASS")
      (EV/"recheck-browser-network.json").write_text(json.dumps(routes,indent=2))
      browser.close()
    # Actual metrics endpoint with PostgreSQL observer role, including aggregate worker metric.
    m=httpx.get(API+"/metrics",trust_env=False);assert m.status_code==200 and "studio_workers 1" in m.text
    (EV/"recheck-pg-metrics.txt").write_text(m.text)
    result("real_postgresql_metrics","PASS")
    (EV/"recheck-results.json").write_text(json.dumps(findings,indent=2))
  finally:
    for p,f in procs:p.terminate()
    for p,f in procs:
      try:p.wait(timeout=12)
      except subprocess.TimeoutExpired:p.kill();p.wait()
      f.close()
    run([str(BIN/"pg_ctl"),"-D",str(pgdata),"-m","fast","-w","stop"],stdout=subprocess.DEVNULL)

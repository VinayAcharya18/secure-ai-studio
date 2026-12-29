"""Full Compose smoke checks on running owned localhost demo, no publishing.
Run after docker compose up -d --build --wait. Does not change the stack.
"""
import os,time,json
from concurrent.futures import ThreadPoolExecutor
import httpx
def port(name,default):
    # Read only port values from local .env, never emit secrets.
    if name in os.environ:return os.environ[name]
    try:
        for line in open(".env"):
            if line.startswith(name+"="):return line.strip().split("=",1)[1]
    except FileNotFoundError:pass
    return str(default)
edge="http://127.0.0.1:"+port("EDGE_PORT",8080)
grafana="http://127.0.0.1:"+port("GRAFANA_PORT",3000)
monitor="http://127.0.0.1:9095"
prometheus="http://127.0.0.1:9090"
alerts="http://127.0.0.1:9093"
with httpx.Client(trust_env=False,timeout=5) as client:
    def until(label,fn,timeout=120):
        end=time.monotonic()+timeout
        while time.monotonic()<end:
            try:
                if fn():print("PASS:",label,flush=True);return
            except (httpx.HTTPError,ValueError,KeyError,TypeError):pass
            time.sleep(2)
        raise AssertionError("Timed out: "+label)
    until("Nginx -> API health",lambda:client.get(edge+"/api/health").json().get("status")=="ok")
    assert 'const API_BASE = "/api"' in client.get(edge+"/app.js").text
    assert client.get(edge+"/metrics").status_code==404
    assert client.get(edge+"/.env").status_code==403
    assert client.get(edge+"/api/jobs").status_code==401
    print("PASS: same-origin frontend, metrics blocked, secret path blocked, anonymous API denied")
    assert client.post(edge+"/api/login",content=b"x"*17000).status_code==413
    print("PASS: Nginx rejects oversized request (413)")
    with ThreadPoolExecutor(max_workers=25) as pool:
        results=list(pool.map(lambda _:client.get(edge+"/api/challenge"),range(25)))
    assert any(r.status_code==429 and "text/html" in r.headers.get("content-type","") for r in results),[r.status_code for r in results]
    print("PASS: Nginx rate-limits bounded burst (429)")
    until("live monitor connected and healthy worker",lambda:(lambda s:s["probe"] and s["available"] and s["metrics"]["workers"]>=1)(client.get(monitor+"/state").json()))
    until("Prometheus ready",lambda:client.get(prometheus+"/-/ready").status_code==200)
    def active_target(job):
        r=client.get(prometheus+"/api/v1/query",params={"query":f'up{{job="{job}"}}'}).json()
        return r["status"]=="success" and any(v["value"][1]=="1" for v in r["data"]["result"])
    until("Prometheus scraping API",lambda:active_target("studio-api"))
    until("Prometheus scraping monitor",lambda:active_target("studio-probe"))
    until("Alertmanager ready",lambda:client.get(alerts+"/-/ready").status_code==200)
    until("Grafana database healthy",lambda:client.get(grafana+"/api/health").json().get("database")=="ok")
print("Full Compose smoke checks passed.")

"""Independent synthetic browser-config probe, live dashboard and Prometheus exporter."""
import json,os,re,threading,time,urllib.request,urllib.error
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from collections import deque
API=os.getenv("API_URL","http://127.0.0.1:8000")
EDGE=os.getenv("EDGE_URL",API)
INTERVAL=float(os.getenv("MONITOR_INTERVAL","15"))
state={"available":False,"probe":False,"alerts":[],"history":[],"metrics":{}}
lock=threading.Lock()
def fetch(url):
    with urllib.request.urlopen(url,timeout=4) as r:return r.read().decode()
def sample():
    raw=fetch(API+"/metrics")
    vals={}
    for line in raw.splitlines():
        if not line or line.startswith("#"):continue
        key,val=line.rsplit(" ",1);vals[key]=float(val)
    groups={k:sum(v for n,v in vals.items() if n.startswith("studio_http_requests_total{") and re.search(pattern,n)) for k,pattern in {"requests":'status="\\d+"',"errors":'status="5\\d\\d"',"auth":'status="(?:401|403)"',"limited":'status="429"'}.items()}
    for k in ("queued","running","succeeded","failed"):groups[k]=vals.get(f'studio_jobs{{status="{k}"}}',0)
    groups["workers"]=vals.get("studio_workers",0)
    groups["oldest"]=vals.get("studio_queue_oldest_seconds",0)
    groups["latency_ms"]=1000*vals.get("studio_http_duration_seconds_sum",0)/max(1,vals.get("studio_http_duration_seconds_count",0))
    groups["count"]=vals.get("studio_http_duration_seconds_count",0)
    return groups
def probe():
    try:
        page=fetch(EDGE+"/");script=fetch(EDGE+"/app.js")
        return bool('/app.js' in page and re.search(r'const API_BASE\s*=\s*"/api"\s*;',script) and json.loads(fetch(EDGE+"/api/health"))["status"]=="ok")
    except Exception:return False
def run():
    history=deque(maxlen=60);prev=None;last=time.monotonic()
    while True:
        t=time.time();p=probe()
        try:m=sample();available=True
        except Exception:m={};available=False
        dt=max(1,time.monotonic()-last)
        rate=lambda k:max(0,m.get(k,0)-(prev or m).get(k,0))/dt
        alerts=[]
        def alert(name,active,detail,severity):
            if active:alerts.append({"name":name,"state":"FIRING","detail":detail,"severity":severity})
        alert("FrontendGenerationJourneyBroken",not p,"Check deployed API base and edge health immediately.","critical")
        alert("MetricsUnavailable",not available,"Check API /metrics and database.","critical")
        alert("WorkerUnavailable",available and m["workers"]==0,"Check worker logs, lease recovery and restart.","critical")
        alert("QueueBacklog",available and (m["queued"]>20 or m["oldest"]>180),"Scale workers; inspect job age and dependencies.","warning")
        alert("GenerationFailures",available and m["failed"]>0 and m["failed"]/max(1,m["failed"]+m["succeeded"])>.05,"Investigate job errors and released reservations.","warning")
        alert("HighAPIErrorRate",available and rate("errors")>.2,"Inspect API traces and rollback if release-related.","critical")
        alert("RepeatedAuthorizationFailures",available and rate("auth")>=.5,"Review synthetic or malicious authorization denials.","warning")
        alert("AbnormalAPIRequests",available and (rate("requests")>10 or rate("limited")>.5),"Review rate limits and request patterns.","warning")
        m["request_rate"]=round(rate("requests"),2);m["error_rate"]=round(rate("errors"),2);m["denial_rate"]=round(rate("auth"),2);m["rate_limited_rate"]=round(rate("limited"),2)
        history.append({"ts":t,"queued":m.get("queued",0),"running":m.get("running",0),"requests":m["request_rate"]})
        with lock:
            state.update({"available":available,"probe":p,"alerts":alerts,"history":list(history),"metrics":m,"updated":t})
        print(json.dumps({"service":"monitor","ts":t,"probe":p,"metrics_available":available,"alerts":[a["name"] for a in alerts]}),flush=True)
        prev=m if available else None;last=time.monotonic();time.sleep(INTERVAL)
HTML="""<!doctype html><html><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Studio · Live operations</title><style>
*{box-sizing:border-box}body{font:15px system-ui;background:#101827;color:#e2e8f0;margin:0}main{max-width:1160px;margin:auto;padding:30px}header{display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #334155;padding-bottom:18px}h1{font-size:27px;margin:0}h2{font-size:17px;margin-top:28px}.sub{color:#94a3b8;font-size:13px;margin-top:5px}.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:20px 0}.metric,.panel{background:#1b2637;border:1px solid #334155;border-radius:12px;padding:16px}.metric label{color:#b3c0d3;font-size:12px}.metric strong{display:block;font-size:28px;margin-top:9px}.panel{margin-top:12px}.green{color:#48d6a4}.red{color:#ff8585}.status{font-size:12px;font-weight:bold}.alert{padding:10px 0;border-bottom:1px solid #334155;display:flex;gap:14px;align-items:center}.alert:last-child{border:0}.badge{background:#602d38;color:#ffb4b4;padding:5px 9px;border-radius:5px;font-size:11px;font-weight:800}.muted{color:#94a3b8}svg{width:100%;height:170px;display:block}@media(max-width:700px){.grid{grid-template-columns:repeat(2,1fr)}main{padding:16px}}
</style></head><body><main><header><div><h1>Studio / Live operations</h1><div class=sub>Independent monitor · real captured application metrics</div></div><div class=status id=live>Connecting…</div></header><div class=grid id=tiles></div><div class=panel><h2>Queue and request activity</h2><div class=sub>Recent monitor samples · queued jobs (violet), running jobs (green)</div><svg viewBox="0 0 1000 170" id=chart aria-label="Queue history"></svg></div><div class=panel><h2>Active alerts</h2><div id=alerts></div></div><div class=sub id=stamp></div></main><script>
const tiles=[['requests','Total requests'],['request_rate','Requests / sec'],['error_rate','5xx / sec'],['latency_ms','Mean latency (ms)'],['queued','Queued jobs'],['running','Running jobs'],['failed','Failed jobs'],['workers','Healthy workers'],['succeeded','Succeeded jobs'],['oldest','Oldest queue age (s)'],['denial_rate','Denied / sec'],['rate_limited_rate','Rate limited / sec']];
function node(tag,text,cls){let n=document.createElement(tag);n.textContent=text;if(cls)n.className=cls;return n;}
async function refresh(){try{let s=await (await fetch('/state')).json(),m=s.metrics;let live=document.getElementById('live');live.textContent=s.probe?'● FRONTEND HEALTHY':'● FRONTEND PROBE FAILED';live.className='status '+(s.probe?'green':'red');let root=document.getElementById('tiles');root.replaceChildren();for(let [k,l] of tiles){let d=node('div','','metric');d.append(node('label',l),node('strong',Number.isFinite(m[k])?Number(m[k].toFixed(2)).toString():'—'));root.append(d);}let a=document.getElementById('alerts');a.replaceChildren();if(!s.alerts.length)a.append(node('p','No active alerts','green'));for(let al of s.alerts){let d=node('div','','alert');d.append(node('span',al.state,'badge'),node('strong',al.name),node('span',al.detail,'muted'));a.append(d);}let chart=document.getElementById('chart');chart.replaceChildren();let h=s.history,max=Math.max(1,...h.map(x=>Math.max(x.queued,x.running)));for(let k of ['queued','running']){let p=document.createElementNS('http://www.w3.org/2000/svg','polyline');p.setAttribute('points',h.map((x,i)=>(15+i*970/Math.max(1,h.length-1))+','+(150-x[k]*130/max)).join(' '));p.setAttribute('fill','none');p.setAttribute('stroke',k==='queued'?'#a78bfa':'#48d6a4');p.setAttribute('stroke-width','3');chart.append(p);}document.getElementById('stamp').textContent='Last sample: '+new Date(s.updated*1000).toLocaleString()+' · metric source '+(s.available?'connected':'unavailable');}catch(e){document.getElementById('live').textContent='Monitor unavailable';}}refresh();setInterval(refresh,1500);
</script></body></html>"""
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        with lock:s=json.loads(json.dumps(state))
        if self.path=="/state":content=json.dumps(s);mime="application/json"
        elif self.path=="/metrics":content=f'studio_frontend_probe_success {int(s["probe"])}\n';mime="text/plain"
        elif self.path=="/":content=HTML;mime="text/html; charset=utf-8"
        else:self.send_error(404);return
        self.send_response(200);self.send_header("Content-Type",mime);self.send_header("Cache-Control","no-store");self.end_headers();self.wfile.write(content.encode())
    def do_POST(self):
        if self.path!="/alerts":self.send_error(404);return
        try:
            length=int(self.headers.get("Content-Length","0"))
            if not 0<length<65536:self.send_error(413);return
            data=json.loads(self.rfile.read(length))
            print(json.dumps({"service":"monitor","event":"alertmanager_webhook","status":data.get("status"),"alerts":[a.get("labels",{}).get("alertname") for a in data.get("alerts",[])]}),flush=True)
            self.send_response(204);self.end_headers()
        except Exception:self.send_error(400)
    def log_message(self,*args):pass
if __name__=="__main__":
    threading.Thread(target=run,daemon=True).start()
    ThreadingHTTPServer(("0.0.0.0",int(os.getenv("MONITOR_PORT","9095"))),Handler).serve_forever()

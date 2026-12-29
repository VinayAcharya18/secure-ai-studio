"""Exercise native alert delivery on the isolated CI demo; never run on production."""
import json
import subprocess
import time

import httpx

def compose(*args):
    return subprocess.run(["docker","compose",*args],check=True,text=True,capture_output=True).stdout

with httpx.Client(timeout=5,trust_env=False) as client:
    def until(description, check, timeout=180):
        deadline=time.monotonic()+timeout
        while time.monotonic()<deadline:
            try:
                if check():
                    print("PASS:",description,flush=True)
                    return
            except (httpx.HTTPError,KeyError,ValueError):
                pass
            time.sleep(3)
        raise AssertionError("Timed out: "+description)

    def prom_firing():
        data=client.get("http://127.0.0.1:9090/api/v1/alerts").json()
        return any(a["labels"].get("alertname")=="WorkerUnavailable" and a["state"]=="firing" for a in data["data"]["alerts"])

    def delivered(status):
        for line in compose("logs","--no-color","monitor").splitlines():
            try:
                event=json.loads(line.split("|",1)[-1].strip())
            except ValueError:
                continue
            if event.get("event")=="alertmanager_webhook" and event.get("status")==status and "WorkerUnavailable" in event.get("alerts",[]):
                return True
        return False

    try:
        compose("stop","worker")
        until("native Prometheus WorkerUnavailable firing",prom_firing)
        until("native Alertmanager webhook delivered",lambda:delivered("firing"))
    finally:
        compose("start","worker")
    until("worker healthy after restart",lambda:client.get("http://127.0.0.1:9095/state").json()["metrics"]["workers"]>=1)
    until("native Prometheus WorkerUnavailable recovered",lambda:not prom_firing())
    # The local receiver may group several alerts, so resolution is checked in Prometheus.
print("Native alert firing, webhook delivery and recovery verified.")

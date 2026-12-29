from pathlib import Path
import ast,json,subprocess,sys,yaml
root=Path(__file__).resolve().parents[1]
checks=[]
for p in sorted((root/"studio").glob("*.py"))+sorted((root/"scripts").glob("*.py"))+sorted((root/"tests").glob("*.py")):
    ast.parse(p.read_text());checks.append(p.relative_to(root).as_posix())
for p in list(root.rglob("*.yml"))+list(root.rglob("*.yaml")):
    yaml.safe_load(p.read_text());checks.append(p.relative_to(root).as_posix())
for p in [root/"ops/grafana/dashboards/studio.json"]:
    json.loads(p.read_text());checks.append(p.relative_to(root).as_posix())
for p in (root/"scripts").glob("*.sh"):
    subprocess.run(["bash","-n",str(p)],check=True);checks.append(p.relative_to(root).as_posix())
subprocess.run(["sh","-n",str(root/"db/init.sh")],check=True)
subprocess.run(["node","--check",str(root/"web/app.js")],check=True)
print("PASS: syntax parsing for",len(checks)+2,"files")
print("\n".join(checks))
print("NOTE: parsing is not runtime verification or vulnerability scanning.")

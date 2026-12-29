from pathlib import Path
import secrets
path=Path(".env")
if path.exists():raise SystemExit(".env exists; refusing to overwrite")
keys=["POSTGRES_PASSWORD","API_DB_PASSWORD","WORKER_DB_PASSWORD","OBSERVER_DB_PASSWORD","GRAFANA_PASSWORD"]
with path.open("x") as f:
    path.chmod(0o600)
    for key in keys:f.write(f"{key}={secrets.token_hex(24)}\n")
    f.write("EDGE_PORT=8080\nGRAFANA_PORT=3000\nSIM_MIN_SECONDS=30\nSIM_MAX_SECONDS=90\nWORKER_CONCURRENCY=4\n")
print("Created ignored .env with randomly generated local passwords.")

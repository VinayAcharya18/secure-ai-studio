"""Run inside API container or local profile; stdout is sensitive ephemeral session file."""
import json,secrets,time
from studio import db,auth
out=[]
for i in range(50):
    owner=db.register(f"load-{secrets.token_hex(8)}@example.test",auth.hash_password(secrets.token_urlsafe(32)))
    token=secrets.token_urlsafe(32)
    with db.tx(owner) as c:db.sql(c,"INSERT INTO sessions(token_hash,owner,expires) VALUES(?,?,?)",(auth.token_hash(token),owner,time.time()+3600))
    out.append({"token":token,"key":"load-"+secrets.token_hex(12)})
print(json.dumps(out))

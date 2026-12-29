"""Run inside API container after Compose starts. Synthetic RLS and queue checks."""
import secrets,time
from studio import db,auth
a=db.register("pg-a-"+secrets.token_hex(5)+"@example.test",auth.hash_password(secrets.token_urlsafe(32)))
b=db.register("pg-b-"+secrets.token_hex(5)+"@example.test",auth.hash_password(secrets.token_urlsafe(32)))
j,new=db.submit(a,"pg-"+secrets.token_hex(8),"Fictional test","pg-check")
assert new and db.account(a)["reserved"]==1
# Intentionally omit owner filter to test PostgreSQL policy itself, not just app filtering.
with db.tx(b,False) as c:
    assert db.sql(c,"SELECT id FROM jobs WHERE id=?",(j,)).fetchone() is None
    assert db.sql(c,"SELECT owner FROM accounts WHERE owner=?",(a,)).fetchone() is None
with db.tx(a,False) as c:
    assert db.sql(c,"SELECT id FROM jobs WHERE id=?",(j,)).fetchone()["id"]==j
with db.tx(write=False) as c:
    assert db.sql(c,"SELECT id FROM jobs WHERE id=?",(j,)).fetchone() is None
assert db.lookup(b,j) is None
for _ in range(120):
    if db.lookup(a,j)["status"]=="succeeded":break
    time.sleep(1)
else:raise AssertionError("Worker did not finish")
assert db.account(a)=={"balance":99,"reserved":0,"available":99}
print("PostgreSQL RLS, cross-user denial, separate worker, credit settlement: PASS")

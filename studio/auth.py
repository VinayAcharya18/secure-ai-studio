import hashlib,hmac,secrets,time
from studio import db
def hash_password(password):
    salt=secrets.token_hex(16)
    return salt+":"+hashlib.pbkdf2_hmac("sha256",password.encode(),bytes.fromhex(salt),310000).hex()
def verify(password,stored):
    try:
        salt,digest=stored.split(":")
        return hmac.compare_digest(digest,hashlib.pbkdf2_hmac("sha256",password.encode(),bytes.fromhex(salt),310000).hex())
    except (ValueError,AttributeError):return False
def token_hash(token):return hashlib.sha256(token.encode()).hexdigest()
def login(email,password):
    with db.tx(write=False) as c:
        row=db.sql(c,"SELECT id,password FROM users WHERE email=?",(email,)).fetchone()
    if not row:
        hash_password(password)
        return None
    if not verify(password,row["password"]):return None
    token=secrets.token_urlsafe(32)
    with db.tx(row["id"]) as c:
        db.sql(c,"INSERT INTO sessions(token_hash,owner,expires) VALUES(?,?,?)",(token_hash(token),row["id"],time.time()+3600))
    return token
def authenticate(token):
    with db.tx(write=False) as c:
        row=db.sql(c,"SELECT u.id,u.email,u.role FROM sessions s JOIN users u ON u.id=s.owner WHERE s.token_hash=? AND s.expires>?",(token_hash(token),time.time())).fetchone()
        return dict(row) if row else None
def logout(token):
    with db.tx() as c:db.sql(c,"DELETE FROM sessions WHERE token_hash=?",(token_hash(token),))

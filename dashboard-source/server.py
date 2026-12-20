#!/usr/bin/env python3
"""CarryBee local operations app: stdlib HTTP + SQLite API."""
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, unquote
from pathlib import Path
import sqlite3, json, csv, io, mimetypes, datetime, os, secrets, hashlib, hmac, re
from http.cookies import SimpleCookie

ROOT = Path(__file__).resolve().parent
DB = ROOT / 'data' / 'carrybee.sqlite3'
SEED = ROOT / 'data' / 'orders.json'
STATUSES = {'Pending', 'Picked Up', 'In Transit', 'Delivery', 'Return', 'Lost', 'Cancelled'}

def connect():
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON'); return c

def init_db():
    DB.parent.mkdir(parents=True, exist_ok=True)
    with connect() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS orders(order_id INTEGER PRIMARY KEY,status TEXT NOT NULL,delivery_man_id INTEGER,delivery_man_name TEXT,working_area TEXT,pickup_city TEXT,delivery_city TEXT,pickup_date TEXT,delivery_date TEXT,duration_hours REAL,sla_hours REAL,sla_breached INTEGER DEFAULT 0,created_at TEXT NOT NULL,updated_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS riders(delivery_man_id INTEGER PRIMARY KEY,name TEXT NOT NULL,working_area TEXT NOT NULL,active INTEGER NOT NULL DEFAULT 1,created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS activity(id INTEGER PRIMARY KEY AUTOINCREMENT,entity TEXT NOT NULL,entity_id TEXT,action TEXT NOT NULL,details TEXT NOT NULL,created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS admin_users(id INTEGER PRIMARY KEY CHECK(id=1),name TEXT NOT NULL,email TEXT NOT NULL UNIQUE,password_hash TEXT NOT NULL,password_salt TEXT NOT NULL,created_at TEXT NOT NULL,updated_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS admin_sessions(token_hash TEXT PRIMARY KEY,user_id INTEGER NOT NULL,created_at TEXT NOT NULL,expires_at TEXT NOT NULL,FOREIGN KEY(user_id) REFERENCES admin_users(id) ON DELETE CASCADE);
        CREATE TABLE IF NOT EXISTS auth_failures(email TEXT PRIMARY KEY,failures INTEGER NOT NULL,window_started TEXT NOT NULL,locked_until TEXT);''')
        columns={row[1] for row in c.execute('PRAGMA table_info(admin_users)')}
        if 'avatar' not in columns: c.execute('ALTER TABLE admin_users ADD COLUMN avatar TEXT')
        c.execute('DELETE FROM admin_sessions WHERE expires_at < ?', (datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),))
        if c.execute('SELECT COUNT(*) FROM orders').fetchone()[0]==0:
            rows=json.loads(SEED.read_text()) if SEED.exists() else []
            now=datetime.datetime.now().isoformat(timespec='seconds')
            for x in rows:
                c.execute('INSERT INTO orders VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(x['order_id'],x.get('status','Pending'),x.get('delivery_man_id'),x.get('delivery_man_name'),x.get('working_area'),x.get('pickup_city'),x.get('delivery_city'),x.get('pickup_date'),x.get('delivery_date'),x.get('duration_hours'),x.get('sla_hours'),int(bool(x.get('sla_breached'))),now,now))
            for x in c.execute('SELECT DISTINCT delivery_man_id,delivery_man_name,working_area FROM orders WHERE delivery_man_id IS NOT NULL'):
                c.execute('INSERT OR IGNORE INTO riders VALUES(?,?,?,?,?)',(x['delivery_man_id'],x['delivery_man_name'] or f"Rider {x['delivery_man_id']}",x['working_area'] or 'Unassigned',1,now))
            c.execute('INSERT INTO activity(entity,entity_id,action,details,created_at) VALUES(?,?,?,?,?)',('system','seed','Data imported',f'{len(rows)} historical orders loaded from assessment dataset',now))

def iso(): return datetime.datetime.now().isoformat(timespec='seconds')
def record(c, entity, eid, action, details): c.execute('INSERT INTO activity(entity,entity_id,action,details,created_at) VALUES(?,?,?,?,?)',(entity,str(eid),action,details,iso()))
def rowdict(r):
    d=dict(r)
    if 'sla_breached' in d: d['sla_breached']=bool(d['sla_breached'])
    return d

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def send(self, status, body, typ='application/json; charset=utf-8', extra_headers=None):
        data=body if isinstance(body,bytes) else (json.dumps(body,ensure_ascii=False).encode() if typ.startswith('application/json') else str(body).encode())
        self.send_response(status); self.send_header('Content-Type',typ); self.send_header('Content-Length',str(len(data))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('X-Frame-Options','DENY'); self.send_header('Referrer-Policy','no-referrer');
        if typ.startswith('text/csv'): self.send_header('Content-Disposition','attachment; filename=carrybee-orders.csv')
        
        for key,value in (extra_headers or []): self.send_header(key,value)
        self.end_headers(); self.wfile.write(data)
    def cookie_token(self):
        jar=SimpleCookie(); jar.load(self.headers.get('Cookie',''))
        morsel=jar.get('carrybee_session')
        return morsel.value if morsel else ''
    def current_user(self):
        token=self.cookie_token()
        if not token: return None
        digest=hashlib.sha256(token.encode()).hexdigest()
        now=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
        with connect() as c:
            row=c.execute('SELECT u.id,u.name,u.email,u.avatar,s.expires_at FROM admin_sessions s JOIN admin_users u ON u.id=s.user_id WHERE s.token_hash=? AND s.expires_at>?',(digest,now)).fetchone()
        return dict(row) if row else None
    def session_cookie(self,token,max_age=43200):
        secure='; Secure' if self.headers.get('X-Forwarded-Proto','').lower()=='https' else ''
        return ('carrybee_session='+token+'; HttpOnly; SameSite=Strict; Path=/; Max-Age='+str(max_age)+secure)
    def create_session(self,user_id):
        token=secrets.token_urlsafe(32); digest=hashlib.sha256(token.encode()).hexdigest()
        now=datetime.datetime.now(datetime.timezone.utc); created=now.isoformat(timespec='seconds'); expires=(now+datetime.timedelta(hours=12)).isoformat(timespec='seconds')
        with connect() as c:
            c.execute('DELETE FROM admin_sessions WHERE expires_at < ?', (created,))
            c.execute('INSERT INTO admin_sessions(token_hash,user_id,created_at,expires_at) VALUES(?,?,?,?)',(digest,user_id,created,expires))
        return token,expires
    def public_user(self,user): return {'id':user['id'],'name':user['name'],'email':user['email'],'avatar':user.get('avatar') if isinstance(user,dict) else user['avatar'],'role':'ADMIN'}
    def reject_untrusted_origin(self):
        origin=self.headers.get('Origin')
        if origin and urlparse(origin).netloc != self.headers.get('Host'):
            self.send(403,{'error':'Request origin is not allowed'}); return True
        return False
    def password_hash(self,password,salt):
        return hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),310000).hex()
    def require_auth(self):
        user=self.current_user()
        if not user: self.send(401,{'error':'Admin sign-in required'})
        return user
    def body(self):
        try: n=int(self.headers.get('Content-Length','0'))
        except (TypeError, ValueError): raise ValueError('Invalid request body length')
        if n < 0 or n > 1500000: raise ValueError('Request body is too large')
        raw=self.rfile.read(n)
        data=json.loads(raw or b'{}')
        if not isinstance(data,dict): raise ValueError('JSON request must be an object')
        return data
    def do_GET(self):
        p=urlparse(self.path); path=unquote(p.path); q=parse_qs(p.query)
        if path=='/api/auth/status':
            with connect() as c: needed=c.execute('SELECT COUNT(*) FROM admin_users').fetchone()[0]==0
            self.send(200,{'setup_required':needed}); return
        if path=='/api/auth/session':
            user=self.current_user()
            if not user: self.send(401,{'error':'Admin sign-in required'}); return
            self.send(200,{'user':self.public_user(user),'expires_at':user['expires_at']}); return
        if path.startswith('/api/') and not self.require_auth(): return
        try:
            with connect() as c:
                if path=='/api/orders':
                    sql='SELECT * FROM orders WHERE 1=1'; args=[]
                    for col,key in [('status','status'),('delivery_city','city'),('delivery_man_id','rider')]:
                        v=q.get(key,['all'])[0]
                        if v!='all': sql+=f' AND {col}=?'; args.append(v)
                    term=q.get('q',[''])[0].strip()
                    if term: sql+=' AND (CAST(order_id AS TEXT) LIKE ? OR delivery_man_name LIKE ? OR delivery_city LIKE ? OR pickup_city LIKE ?)'; args += [f'%{term}%']*4
                    sql+=' ORDER BY COALESCE(delivery_date,pickup_date) DESC,order_id DESC'
                    self.send(200,[rowdict(x) for x in c.execute(sql,args)]); return
                if path=='/api/riders': self.send(200,[rowdict(x) for x in c.execute('SELECT * FROM riders ORDER BY active DESC,name')]); return
                if path=='/api/cities':
                    self.send(200,[rowdict(x) for x in c.execute('SELECT delivery_city AS city,COUNT(*) AS orders,SUM(status="Delivery") AS delivered,SUM(status="Return") AS returned,SUM(status="Lost") AS lost FROM orders WHERE delivery_city IS NOT NULL AND delivery_city!="" GROUP BY delivery_city ORDER BY orders DESC')]); return
                if path=='/api/activity': self.send(200,[rowdict(x) for x in c.execute('SELECT * FROM activity ORDER BY id DESC LIMIT 100')]); return
                if path=='/api/summary':
                    rows=c.execute('SELECT COUNT(*) n,SUM(status="Delivery") delivered,SUM(status="Return") returned,SUM(status="Lost") lost,SUM(sla_breached) breaches,COUNT(DISTINCT delivery_man_id) riders FROM orders').fetchone(); self.send(200,rowdict(rows)); return
                if path=='/api/export.csv':
                    out=io.StringIO(); cur=c.execute('SELECT order_id,status,delivery_man_name,working_area,pickup_city,delivery_city,pickup_date,delivery_date,duration_hours,sla_hours,sla_breached FROM orders ORDER BY order_id'); w=csv.writer(out); w.writerow([d[0] for d in cur.description]); w.writerows(cur.fetchall()); self.send(200,out.getvalue(),'text/csv; charset=utf-8'); return
            if path=='/' or path=='/index.html': path='/index.html'
            file=(ROOT/path.lstrip('/')).resolve()
            if ROOT not in file.parents and file!=ROOT: self.send(403,{'error':'Forbidden'}); return
            public_files={'index.html','app.js','auth.js','styles.css'}
            is_asset=Path('assets') in file.relative_to(ROOT).parents if ROOT in file.parents else False
            if file.is_file() and (file.relative_to(ROOT).as_posix() in public_files or (is_asset and file.suffix.lower() in {'.png','.jpg','.jpeg','.webp','.svg','.woff','.woff2'})):
                self.send(200,file.read_bytes(),mimetypes.guess_type(file.name)[0] or 'application/octet-stream'); return
            self.send(404,{'error':'Not found'})
        except Exception as e: self.send(500,{'error':str(e)})
    def do_POST(self):
        try:
            data=self.body(); path=urlparse(self.path).path
            if path in {'/api/auth/setup','/api/auth/login','/api/auth/logout','/api/auth/password'} and self.reject_untrusted_origin(): return
            if path=='/api/auth/setup':
                name=str(data.get('name','')).strip(); email=str(data.get('email','')).strip().lower(); password=str(data.get('password',''))
                if not name or len(name)>80 or not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',email): self.send(400,{'error':'Enter a name and valid email address'}); return
                if len(password)<8: self.send(400,{'error':'Use a password with at least 8 characters'}); return
                with connect() as c:
                    c.execute('BEGIN IMMEDIATE')
                    if c.execute('SELECT COUNT(*) FROM admin_users').fetchone()[0]: self.send(409,{'error':'Admin setup is already complete'}); return
                    salt=secrets.token_hex(16); now=iso(); c.execute('INSERT INTO admin_users(id,name,email,password_hash,password_salt,created_at,updated_at) VALUES(1,?,?,?,?,?,?)',(name,email,self.password_hash(password,salt),salt,now,now))
                token,expires=self.create_session(1)
                with connect() as c: user=dict(c.execute('SELECT id,name,email,avatar FROM admin_users WHERE id=1').fetchone())
                self.send(201,{'user':self.public_user(user),'expires_at':expires},extra_headers=[('Set-Cookie',self.session_cookie(token))]); return
            if path=='/api/auth/login':
                email=str(data.get('email','')).strip().lower(); password=str(data.get('password',''))
                now=datetime.datetime.now(datetime.timezone.utc); current=now.isoformat(timespec='seconds')
                with connect() as c:
                    fail=c.execute('SELECT failures,window_started,locked_until FROM auth_failures WHERE email=?',(email,)).fetchone()
                    if fail and fail['locked_until'] and fail['locked_until']>current: self.send(429,{'error':'Too many attempts. Try again in 15 minutes.'}); return
                    user=c.execute('SELECT * FROM admin_users WHERE email=?',(email,)).fetchone()
                    valid=bool(user and hmac.compare_digest(self.password_hash(password,user['password_salt']),user['password_hash']))
                    if not valid:
                        window_start=datetime.datetime.fromisoformat(fail['window_started']) if fail else now
                        count=(fail['failures']+1) if fail and (now-window_start).total_seconds()<900 else 1
                        locked=(now+datetime.timedelta(minutes=15)).isoformat(timespec='seconds') if count>=5 else None
                        c.execute('INSERT INTO auth_failures(email,failures,window_started,locked_until) VALUES(?,?,?,?) ON CONFLICT(email) DO UPDATE SET failures=excluded.failures,window_started=excluded.window_started,locked_until=excluded.locked_until',(email,count,current,locked))
                        self.send(401,{'error':'Email or password is incorrect'}); return
                    c.execute('DELETE FROM auth_failures WHERE email=?',(email,))
                token,expires=self.create_session(user['id']); self.send(200,{'user':self.public_user(user),'expires_at':expires},extra_headers=[('Set-Cookie',self.session_cookie(token))]); return
            if path=='/api/auth/logout':
                token=self.cookie_token()
                if token:
                    with connect() as c: c.execute('DELETE FROM admin_sessions WHERE token_hash=?',(hashlib.sha256(token.encode()).hexdigest(),))
                self.send(200,{'ok':True},extra_headers=[('Set-Cookie',self.session_cookie('',0))]); return
            if path=='/api/auth/password':
                user=self.require_auth()
                if not user: return
                old=str(data.get('current_password','')); new=str(data.get('new_password',''))
                if len(new)<8: self.send(400,{'error':'New password must be at least 8 characters'}); return
                with connect() as c:
                    row=c.execute('SELECT * FROM admin_users WHERE id=?',(user['id'],)).fetchone()
                    if not hmac.compare_digest(self.password_hash(old,row['password_salt']),row['password_hash']): self.send(400,{'error':'Current password is incorrect'}); return
                    salt=secrets.token_hex(16); c.execute('UPDATE admin_users SET password_hash=?,password_salt=?,updated_at=? WHERE id=?',(self.password_hash(new,salt),salt,iso(),user['id'])); c.execute('DELETE FROM admin_sessions WHERE user_id=?',(user['id'],))
                token,expires=self.create_session(user['id']); self.send(200,{'ok':True,'expires_at':expires},extra_headers=[('Set-Cookie',self.session_cookie(token))]); return
            if path.startswith('/api/') and not self.require_auth(): return
            with connect() as c:
                if path=='/api/orders':
                    status=data.get('status','Pending')
                    if status not in STATUSES: self.send(400,{'error':'Invalid status'}); return
                    oid=int(data.get('order_id') or (c.execute('SELECT COALESCE(MAX(order_id),4000000)+1 FROM orders').fetchone()[0]))
                    pickup_city=str(data.get('pickup_city') or '').strip(); delivery_city=str(data.get('delivery_city') or '').strip()
                    if not pickup_city or not delivery_city: self.send(400,{'error':'Pickup and delivery cities are required'}); return
                    if len(pickup_city)>120 or len(delivery_city)>120: self.send(400,{'error':'City names must be under 120 characters'}); return
                    rider=c.execute('SELECT * FROM riders WHERE delivery_man_id=? AND active=1',(data.get('delivery_man_id'),)).fetchone() if data.get('delivery_man_id') else None
                    if data.get('delivery_man_id') and not rider: self.send(400,{'error':'Choose an active delivery rider'}); return
                    now=iso(); pickup=data.get('pickup_date') or now; delivery=data.get('delivery_date') or None
                    try:
                        pickup_dt=datetime.datetime.fromisoformat(pickup); delivery_dt=datetime.datetime.fromisoformat(delivery) if delivery else None
                    except (TypeError,ValueError): self.send(400,{'error':'Enter valid pickup and delivery dates'}); return
                    if delivery_dt and delivery_dt < pickup_dt: self.send(400,{'error':'Delivery time must be after pickup time'}); return
                    duration=round((delivery_dt-pickup_dt).total_seconds()/3600,2) if delivery_dt else None
                    try: sla=float(data.get('sla_hours') or 48)
                    except (TypeError,ValueError): self.send(400,{'error':'SLA hours must be a positive number'}); return
                    if not 0 < sla <= 8760: self.send(400,{'error':'SLA hours must be between 0 and 8760'}); return
                    breached=int(bool(duration is not None and duration>sla))
                    c.execute('INSERT INTO orders VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(oid,status,rider['delivery_man_id'] if rider else None,rider['name'] if rider else None,rider['working_area'] if rider else data.get('working_area'),pickup_city,delivery_city,pickup,delivery,duration,sla,breached,now,now)); record(c,'order',oid,'Order created',f'{status} · {pickup_city} → {delivery_city}'); self.send(201,{'order_id':oid}); return
                if path=='/api/riders':
                    name=(data.get('name') or '').strip(); area=(data.get('working_area') or '').strip()
                    if not name or not area: self.send(400,{'error':'Name and working area are required'}); return
                    rid=int(data.get('delivery_man_id') or (c.execute('SELECT COALESCE(MAX(delivery_man_id),500)+1 FROM riders').fetchone()[0])); now=iso()
                    c.execute('INSERT INTO riders VALUES(?,?,?,?,?)',(rid,name,area,1,now)); record(c,'rider',rid,'Rider added',f'{name} · {area}'); self.send(201,{'delivery_man_id':rid}); return
            self.send(404,{'error':'Route not found'})
        except sqlite3.IntegrityError as e: self.send(409,{'error':'That ID already exists'})
        except Exception as e: self.send(400,{'error':str(e)})
    def do_PATCH(self):
        try:
            path=urlparse(self.path).path; bits=path.strip('/').split('/'); data=self.body()
            if path=='/api/auth/profile':
                if self.reject_untrusted_origin(): return
                user=self.require_auth()
                if not user: return
                name=str(data.get('name','')).strip(); email=str(data.get('email','')).strip().lower(); avatar=data.get('avatar',user.get('avatar'))
                if not name or len(name)>80 or not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',email): self.send(400,{'error':'Enter a name and valid email address'}); return
                if avatar is not None and (not isinstance(avatar,str) or len(avatar)>1000000 or not re.fullmatch(r'data:image/(?:png|jpeg|webp);base64,[A-Za-z0-9+/]+={0,2}',avatar)): self.send(400,{'error':'Choose a valid image under 1 MB'}); return
                try:
                    with connect() as c: c.execute('UPDATE admin_users SET name=?,email=?,avatar=?,updated_at=? WHERE id=?',(name,email,avatar,iso(),user['id']))
                except sqlite3.IntegrityError: self.send(409,{'error':'That email is already in use'}); return
                self.send(200,{'user':{'id':user['id'],'name':name,'email':email,'avatar':avatar,'role':'ADMIN'}}); return
            if path.startswith('/api/') and not self.require_auth(): return
            with connect() as c:
                if len(bits)==3 and bits[:2]==['api','orders']:
                    oid=int(bits[2]); old=c.execute('SELECT * FROM orders WHERE order_id=?',(oid,)).fetchone()
                    if not old: self.send(404,{'error':'Order not found'}); return
                    allowed={'status','working_area','pickup_city','delivery_city','pickup_date','delivery_date','sla_hours'}; updates={k:v for k,v in data.items() if k in allowed}
                    if 'status' in updates and updates['status'] not in STATUSES: self.send(400,{'error':'Invalid status'}); return
                    if 'delivery_man_id' in data:
                        rider=c.execute('SELECT * FROM riders WHERE delivery_man_id=? AND active=1',(data['delivery_man_id'],)).fetchone() if data['delivery_man_id'] else None
                        if data['delivery_man_id'] and not rider: self.send(400,{'error':'Choose an active rider'}); return
                        updates['delivery_man_id']=rider['delivery_man_id'] if rider else None; updates['delivery_man_name']=rider['name'] if rider else None; updates['working_area']=rider['working_area'] if rider else updates.get('working_area',old['working_area'])
                    if not updates: self.send(400,{'error':'No editable fields supplied'}); return
                    for key in ('pickup_city','delivery_city','working_area'):
                        if key in updates:
                            updates[key]=str(updates[key] or '').strip()
                            if key in ('pickup_city','delivery_city') and not updates[key]: self.send(400,{'error':'Pickup and delivery cities are required'}); return
                            if len(updates[key])>120: self.send(400,{'error':'City and working area values must be under 120 characters'}); return
                    pickup=updates.get('pickup_date',old['pickup_date']); delivery=updates.get('delivery_date',old['delivery_date'])
                    try:
                        pickup_dt=datetime.datetime.fromisoformat(pickup) if pickup else None; delivery_dt=datetime.datetime.fromisoformat(delivery) if delivery else None
                    except (TypeError,ValueError): self.send(400,{'error':'Enter valid pickup and delivery dates'}); return
                    if pickup_dt and delivery_dt and delivery_dt<pickup_dt: self.send(400,{'error':'Delivery time must be after pickup time'}); return
                    if 'pickup_date' in updates or 'delivery_date' in updates:
                        updates['duration_hours']=round((delivery_dt-pickup_dt).total_seconds()/3600,2) if pickup_dt and delivery_dt else None
                    try: sla=float(updates.get('sla_hours',old['sla_hours']) or 48)
                    except (TypeError,ValueError): self.send(400,{'error':'SLA hours must be a positive number'}); return
                    if not 0 < sla <= 8760: self.send(400,{'error':'SLA hours must be between 0 and 8760'}); return
                    if 'sla_hours' in updates: updates['sla_hours']=sla
                    duration=updates.get('duration_hours',old['duration_hours']); updates['sla_breached']=int(bool(duration is not None and float(duration)>sla))
                    updates['updated_at']=iso(); sql=', '.join(f'{k}=?' for k in updates); c.execute(f'UPDATE orders SET {sql} WHERE order_id=?',(*updates.values(),oid)); detail='; '.join(f'{k}: {old[k]} → {v}' for k,v in updates.items() if old[k]!=v); record(c,'order',oid,'Order updated',detail or 'Order details saved'); self.send(200,{'ok':True}); return
                if len(bits)==3 and bits[:2]==['api','riders']:
                    rid=int(bits[2]); old=c.execute('SELECT * FROM riders WHERE delivery_man_id=?',(rid,)).fetchone()
                    if not old: self.send(404,{'error':'Rider not found'}); return
                    allowed={'name','working_area','active'}; u={k:v for k,v in data.items() if k in allowed}
                    if not u: self.send(400,{'error':'No editable fields supplied'}); return
                    if 'active' in u:
                        if not isinstance(u['active'],bool): self.send(400,{'error':'Active must be true or false'}); return
                        u['active']=int(u['active'])
                    for key in ('name','working_area'):
                        if key in u:
                            u[key]=str(u[key]).strip()
                            if not u[key] or len(u[key])>120: self.send(400,{'error':f'{key.replace("_"," ").title()} is required and must be under 120 characters'}); return
                    assignments=', '.join(f'{key}=:{key}' for key in u); params={**u,'rider_id':rid}; c.execute(f'UPDATE riders SET {assignments} WHERE delivery_man_id=:rider_id',params)
                    record(c,'rider',rid,'Rider updated','; '.join(f'{k}: {v}' for k,v in u.items())); self.send(200,{'ok':True}); return
            self.send(404,{'error':'Route not found'})
        except Exception as e: self.send(400,{'error':str(e)})
    def do_DELETE(self):
        try:
            if urlparse(self.path).path.startswith('/api/') and not self.require_auth(): return
            bits=urlparse(self.path).path.strip('/').split('/')
            if len(bits)==3 and bits[:2]==['api','orders']:
                oid=int(bits[2])
                with connect() as c:
                    cur=c.execute('UPDATE orders SET status="Cancelled",updated_at=? WHERE order_id=?',(iso(),oid))
                    if not cur.rowcount: self.send(404,{'error':'Order not found'}); return
                    record(c,'order',oid,'Order cancelled','Marked cancelled; original row retained for audit'); self.send(200,{'ok':True}); return
            self.send(404,{'error':'Route not found'})
        except Exception as e: self.send(400,{'error':str(e)})

if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser(); ap.add_argument('--host',default='127.0.0.1'); ap.add_argument('--port',type=int,default=4173); a=ap.parse_args(); init_db(); print(f'CarryBee running at http://{a.host}:{a.port}',flush=True); ThreadingHTTPServer((a.host,a.port),Handler).serve_forever()

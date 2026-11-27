import os, json, hmac, hashlib, time, urllib.request
from urllib.parse import parse_qsl
from functools import wraps
from dotenv import load_dotenv
from flask import Flask, request, jsonify, session, render_template
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func

load_dotenv()
db_url = os.getenv('DATABASE_URL', '').strip().strip('"').strip("'")

if not db_url:
    raise RuntimeError("DATABASE_URL is missing")

if db_url.startswith('mysql://'):
    db_url = db_url.replace('mysql://', 'mysql+pymysql://', 1)

app.config['SQLALCHEMY_DATABASE_URI'] = db_url
app.config['SQLALCHEMY_DATABASE_URI'] = db_url
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    telegram_id = db.Column(db.String(40), unique=True, nullable=True)
    name = db.Column(db.String(120), default='Guest')
    username = db.Column(db.String(120), default='')
    balance = db.Column(db.Float, default=0)
    created_at = db.Column(db.DateTime, server_default=func.now())

class Category(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    icon = db.Column(db.String(20), default='✦')
    active = db.Column(db.Boolean, default=True)

class Service(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    category_id = db.Column(db.Integer, db.ForeignKey('category.id'), nullable=False)
    name = db.Column(db.String(180), nullable=False)
    description = db.Column(db.Text, default='')
    price = db.Column(db.Float, nullable=False, default=0) # BDT per unit
    min_qty = db.Column(db.Integer, default=1)
    max_qty = db.Column(db.Integer, default=1000)
    active = db.Column(db.Boolean, default=True)
    category = db.relationship('Category')

class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    service_id = db.Column(db.Integer, db.ForeignKey('service.id'), nullable=False)
    link = db.Column(db.String(500), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    charge = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(30), default='Pending')
    created_at = db.Column(db.DateTime, server_default=func.now())
    service = db.relationship('Service')

class Deposit(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    method = db.Column(db.String(50), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    reference = db.Column(db.String(160), nullable=False)
    status = db.Column(db.String(30), default='Pending')
    created_at = db.Column(db.DateTime, server_default=func.now())

# Telegram WebApp initData signature verification (official HMAC flow)
def telegram_user(init_data):
    token = os.getenv('BOT_TOKEN', '')
    if not token or not init_data:
        return None
    pairs = dict(parse_qsl(init_data, keep_blank_values=True))
    received = pairs.pop('hash', None)
    if not received:
        return None
    auth_date = int(pairs.get('auth_date', '0') or 0)
    if abs(time.time() - auth_date) > 86400:
        return None
    data_check = '\n'.join(f'{k}={v}' for k, v in sorted(pairs.items()))
    secret = hmac.new(b'WebAppData', token.encode(), hashlib.sha256).digest()
    expected = hmac.new(secret, data_check.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, received):
        return None
    try:
        return json.loads(pairs.get('user', '{}'))
    except Exception:
        return None

def current_user():
    uid = session.get('user_id')
    return db.session.get(User, uid) if uid else None

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get('is_admin'):
            return jsonify({'error':'Admin login required'}), 401
        return fn(*args, **kwargs)
    return wrapper

def user_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user():
            return jsonify({'error':'Open this app from Telegram or use demo login'}), 401
        return fn(*args, **kwargs)
    return wrapper

@app.get('/')
def home(): return render_template('index.html')

@app.post('/api/login/telegram')
def telegram_login():
    data = request.get_json(silent=True) or {}
    tg = telegram_user(data.get('initData', ''))
    if not tg: return jsonify({'error':'Telegram verification failed. Open from your bot.'}), 401
    tid = str(tg.get('id'))
    user = User.query.filter_by(telegram_id=tid).first()
    if not user:
        user = User(telegram_id=tid, name=(tg.get('first_name','')+' '+tg.get('last_name','')).strip(), username=tg.get('username',''))
        db.session.add(user)
    else:
        user.name = (tg.get('first_name','')+' '+tg.get('last_name','')).strip() or user.name
        user.username = tg.get('username', user.username)
    db.session.commit(); session['user_id'] = user.id
    return jsonify({'ok':True, 'user':user_json(user)})

@app.post('/api/login/demo')
def demo_login():
    if os.getenv('ALLOW_DEMO_LOGIN','0') != '1': return jsonify({'error':'Demo login disabled'}), 403
    user = User.query.filter_by(telegram_id='DEMO-USER').first()
    if not user:
        user = User(telegram_id='DEMO-USER', name='Demo User', username='demo')
        db.session.add(user); db.session.commit()
    session['user_id'] = user.id
    return jsonify({'ok':True, 'user':user_json(user)})

@app.post('/api/admin/login')
def admin_login():
    data = request.get_json(silent=True) or {}
    if data.get('username') == os.getenv('ADMIN_USERNAME','admin') and data.get('password') == os.getenv('ADMIN_PASSWORD','CHANGE_THIS_PASSWORD'):
        session.clear(); session['is_admin'] = True
        return jsonify({'ok':True})
    return jsonify({'error':'Username or password is incorrect'}), 401

@app.post('/api/admin/logout')
def admin_logout(): session.pop('is_admin',None); return jsonify({'ok':True})

@app.get('/api/catalog')
def catalog():
    cats = Category.query.filter_by(active=True).order_by(Category.id).all()
    services = Service.query.filter_by(active=True).order_by(Service.id.desc()).all()
    return jsonify({'categories':[{'id':c.id,'name':c.name,'icon':c.icon} for c in cats], 'services':[service_json(s) for s in services]})

def service_json(s): return {'id':s.id,'category_id':s.category_id,'category':s.category.name if s.category else '', 'name':s.name,'description':s.description,'price':s.price,'min_qty':s.min_qty,'max_qty':s.max_qty}
def user_json(u): return {'id':u.id,'name':u.name,'username':u.username,'balance':u.balance}

@app.get('/api/me')
@user_required
def me():
    u=current_user(); orders=Order.query.filter_by(user_id=u.id).count(); deposits=db.session.query(func.coalesce(func.sum(Deposit.amount),0)).filter_by(user_id=u.id,status='Approved').scalar()
    spent=db.session.query(func.coalesce(func.sum(Order.charge),0)).filter_by(user_id=u.id).scalar()
    return jsonify({'user':user_json(u),'stats':{'orders':orders,'deposits':float(deposits),'spent':float(spent)}})

@app.post('/api/orders')
@user_required
def create_order():
    data=request.get_json(silent=True) or {}; s=db.session.get(Service, data.get('service_id'))
    try: qty=int(data.get('quantity',0))
    except: qty=0
    link=(data.get('link') or '').strip(); u=current_user()
    if not s or not s.active: return jsonify({'error':'Service not available'}), 400
    if qty < s.min_qty or qty > s.max_qty: return jsonify({'error':f'Quantity must be {s.min_qty}–{s.max_qty}'}), 400
    if not link.startswith(('https://','http://')): return jsonify({'error':'Enter a valid target URL'}), 400
    charge=round(s.price*qty/1000,2)
    if u.balance < charge: return jsonify({'error':'Insufficient balance. Please add funds.'}), 400
    u.balance=round(u.balance-charge,2); o=Order(user_id=u.id,service_id=s.id,link=link,quantity=qty,charge=charge)
    db.session.add(o); db.session.commit()
    return jsonify({'ok':True,'order_id':o.id,'charge':charge,'balance':u.balance})

@app.get('/api/orders')
@user_required
def my_orders():
    rows=Order.query.filter_by(user_id=current_user().id).order_by(Order.id.desc()).limit(100).all()
    return jsonify([{'id':o.id,'service':o.service.name,'quantity':o.quantity,'charge':o.charge,'status':o.status,'link':o.link,'created_at':str(o.created_at)} for o in rows])

@app.post('/api/deposits')
@user_required
def create_deposit():
    data=request.get_json(silent=True) or {}
    try: amount=float(data.get('amount',0))
    except: amount=0
    method=(data.get('method') or '').strip(); ref=(data.get('reference') or '').strip()
    if amount < 10 or amount > 100000 or method not in ['bKash','Nagad','Rocket','Upay','Binance Pay','USDT BEP20'] or len(ref)<4:
        return jsonify({'error':'Check amount, payment method and transaction reference'}),400
    d=Deposit(user_id=current_user().id,method=method,amount=amount,reference=ref); db.session.add(d); db.session.commit()
    return jsonify({'ok':True,'message':'Deposit submitted for admin approval','deposit_id':d.id})

@app.get('/api/admin/summary')
@admin_required
def admin_summary():
    return jsonify({'users':User.query.count(),'orders':Order.query.count(),'pending_orders':Order.query.filter_by(status='Pending').count(),'pending_deposits':Deposit.query.filter_by(status='Pending').count(),'deposits':[{'id':d.id,'user':db.session.get(User,d.user_id).name,'method':d.method,'amount':d.amount,'reference':d.reference} for d in Deposit.query.filter_by(status='Pending').order_by(Deposit.id).all()], 'orders':[{'id':o.id,'user':db.session.get(User,o.user_id).name,'service':o.service.name,'qty':o.quantity,'charge':o.charge,'status':o.status} for o in Order.query.order_by(Order.id.desc()).limit(50).all()]})

@app.post('/api/admin/categories')
@admin_required
def add_category():
    d=request.get_json(silent=True) or {}; name=(d.get('name') or '').strip()
    if not name: return jsonify({'error':'Category name required'}),400
    c=Category(name=name,icon=(d.get('icon') or '✦')[:20]); db.session.add(c); db.session.commit(); return jsonify({'ok':True,'id':c.id})

@app.post('/api/admin/services')
@admin_required
def add_service():
    d=request.get_json(silent=True) or {}
    try: price=float(d.get('price',0)); mn=int(d.get('min_qty',1)); mx=int(d.get('max_qty',1000)); cid=int(d.get('category_id'))
    except: return jsonify({'error':'Invalid numeric values'}),400
    if not Category.query.get(cid) or not d.get('name') or price<0 or mn<1 or mx<mn: return jsonify({'error':'Check service details'}),400
    s=Service(category_id=cid,name=d['name'].strip(),description=d.get('description',''),price=price,min_qty=mn,max_qty=mx)
    db.session.add(s); db.session.commit(); return jsonify({'ok':True,'id':s.id})

@app.post('/api/admin/orders/<int:oid>/status')
@admin_required
def order_status(oid):
    o=db.session.get(Order,oid); status=(request.get_json(silent=True) or {}).get('status')
    if not o or status not in ['Pending','Processing','Completed','Cancelled']: return jsonify({'error':'Invalid order/status'}),400
    if status=='Cancelled' and o.status!='Cancelled':
        u=db.session.get(User,o.user_id); u.balance=round(u.balance+o.charge,2)
    o.status=status; db.session.commit(); return jsonify({'ok':True})

@app.post('/api/admin/deposits/<int:did>/approve')
@admin_required
def approve_deposit(did):
    d=db.session.get(Deposit,did)
    if not d or d.status!='Pending': return jsonify({'error':'Deposit not pending'}),400
    u=db.session.get(User,d.user_id); u.balance=round(u.balance+d.amount,2); d.status='Approved'; db.session.commit(); return jsonify({'ok':True})

@app.post('/api/admin/users/<int:uid>/balance')
@admin_required
def adjust_balance(uid):
    u=db.session.get(User,uid); data=request.get_json(silent=True) or {}
    try: amount=float(data.get('amount'))
    except: amount=0
    if not u or amount==0 or abs(amount)>100000: return jsonify({'error':'Invalid adjustment'}),400
    if u.balance+amount<0: return jsonify({'error':'Balance cannot be negative'}),400
    u.balance=round(u.balance+amount,2); db.session.commit(); return jsonify({'ok':True,'balance':u.balance})

@app.post('/telegram/webhook')
def telegram_webhook():
    # Configure this URL as the bot webhook; optional secret header protects the endpoint.
    expected = os.getenv('TELEGRAM_WEBHOOK_SECRET', '')
    supplied = request.headers.get('X-Telegram-Bot-Api-Secret-Token', '')
    if expected and not hmac.compare_digest(expected, supplied):
        return jsonify({'error':'forbidden'}), 403
    update = request.get_json(silent=True) or {}
    msg = update.get('message') or update.get('edited_message') or {}
    chat_id = (msg.get('chat') or {}).get('id')
    text_in = (msg.get('text') or '').strip()
    if chat_id and text_in.startswith('/start'):
        token = os.getenv('BOT_TOKEN', '')
        webapp = os.getenv('WEBAPP_URL', request.url_root.rstrip('/'))
        if token:
            payload = {'chat_id': chat_id, 'text': 'Welcome to SALMAN PREMIUM STORE! নিচের বাটনে চাপ দিয়ে Store খুলুন।',
                       'reply_markup': {'inline_keyboard': [[{'text':'🛍️ Open Store', 'web_app': {'url': webapp}}]]}}
            req = urllib.request.Request(f'https://api.telegram.org/bot{token}/sendMessage',
                    data=json.dumps(payload).encode(), headers={'Content-Type':'application/json'}, method='POST')
            try:
                with urllib.request.urlopen(req, timeout=8) as resp: resp.read()
            except Exception as exc:
                app.logger.warning('Telegram sendMessage failed: %s', exc)
    return jsonify({'ok':True})

@app.get('/health')
def health(): return {'status':'ok'}

with app.app_context(): db.create_all()

if __name__ == '__main__': app.run(host='0.0.0.0', port=int(os.getenv('PORT',5000)), debug=True)

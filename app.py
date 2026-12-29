import os
import re
import secrets
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import click
from email_validator import validate_email, EmailNotValidError
from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_migrate import Migrate
from flask_wtf.csrf import CSRFProtect
from sqlalchemy.exc import IntegrityError
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.security import generate_password_hash, check_password_hash

from models import db, Account, Application, Drive, Notice, STAGES, BRANCHES, today

app = Flask(__name__)
local = os.getenv('PORTAL_LOCAL') == '1'
if local:
    folder = Path(app.instance_path)
    folder.mkdir(exist_ok=True)
    key = folder / 'local.key'
    if not key.exists():
        with key.open('x') as f:
            key.chmod(0o600)
            f.write(secrets.token_hex(32))
    secret = key.read_text()
    database = os.getenv('LOCAL_DB', 'sqlite:///portal.db')
    storage = 'memory://'
else:
    secret = os.environ['SECRET_KEY']
    database = os.environ['DATABASE_URL']
    storage = os.environ['REDIS_URL']
    if len(secret) < 32 or not database.startswith('mysql+pymysql://') or not storage.startswith(('redis://','rediss://')):
        raise RuntimeError('Configure a strong secret, MySQL and Redis')
    app.config['TRUSTED_HOSTS'] = [os.environ['PORTAL_HOST']]
    app.config['PREFERRED_URL_SCHEME'] = 'https'
    if os.getenv("TRUST_ONE_PROXY") == "1":
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)

app.config.update(SECRET_KEY=secret, SQLALCHEMY_DATABASE_URI=database,
                  SQLALCHEMY_ENGINE_OPTIONS={'pool_pre_ping':True},
                  SESSION_COOKIE_SECURE=not local, SESSION_COOKIE_SAMESITE='Lax',
                  SESSION_COOKIE_HTTPONLY=True, PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
                  MAX_CONTENT_LENGTH=65536)
db.init_app(app)
Migrate(app, db)
CSRFProtect(app)
limiter = Limiter(get_remote_address, app=app, storage_uri=storage)
dummy = generate_password_hash(secrets.token_hex(32), method="pbkdf2:sha256:1000000")

@app.after_request
def headers(response):
    response.headers.update({
        'Content-Security-Policy':"default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
        'X-Content-Type-Options':'nosniff', 'Referrer-Policy':'same-origin',
        'Cache-Control':'no-store'})
    if not local:
        response.headers['Strict-Transport-Security'] = 'max-age=31536000'
    return response

@app.before_request
def authenticate():
    if request.endpoint in ('static','health'):
        return
    g.user = db.session.get(Account, session['uid']) if 'uid' in session else None
    if g.user and (not g.user.active or g.user.version != session.get('version')):
        session.clear()
        g.user = None
    if not g.user and request.endpoint not in ('login','register'):
        return redirect('/login')

def field(name, length=100):
    value = request.form.get(name,'').strip()
    if not 0 < len(value) <= length:
        raise ValueError
    return value

def email(value):
    return validate_email(value, check_deliverability=False, allow_smtputf8=False).normalized.lower()

def hash_password(value):
    if not 12 <= len(value) <= 128 or not value.strip():
        raise ValueError
    return generate_password_hash(value, method="pbkdf2:sha256:1000000")

def number(name, maximum=10):
    raw = field(name, 8)
    if not re.fullmatch(r'\d{1,5}(\.\d{1,2})?',raw) or Decimal(raw)>maximum:
        raise ValueError
    return Decimal(raw)

def choice(name, values):
    value = field(name)
    if value not in values:
        raise ValueError
    return value

def academics(user):
    user.usn = field('usn',24).upper()
    if not re.fullmatch('[A-Z0-9-]{5,24}',user.usn):
        raise ValueError
    user.branch = choice('branch', BRANCHES)
    user.cgpa = number('cgpa')

@app.errorhandler(ValueError)
def invalid(error):
    db.session.rollback()
    flash('Check your entries, including the email, student ID and numeric limits.')
    return redirect(request.path if request.endpoint in ('login','register') else '/')

@app.errorhandler(IntegrityError)
def conflict(error):
    db.session.rollback()
    flash('Record already exists. Check your details or contact the placement office.')
    return redirect('/' if g.user else '/register')

@app.get('/health')
def health():
    db.session.execute(db.text('SELECT 1'))
    return {'status':'ok'}

@app.route('/register', methods=['GET','POST'])
@limiter.limit('8 per hour', methods=['POST'])
def register():
    if request.method=='POST':
        user = Account(name=field('name'), email=email(field('email',254)),
                       role='Student', password=hash_password(request.form.get('password','')))
        academics(user)
        db.session.add(user)
        db.session.commit()
        flash('Registered. Sign in to complete your profile. An officer must verify your academic record before you apply.')
        return redirect('/login')
    return render_template('auth.html', register=True, branches=BRANCHES)

@app.route('/login', methods=['GET','POST'])
@limiter.limit('10 per minute', methods=['POST'])
def login():
    if request.method=='POST':
        user = Account.query.filter_by(email=email(field('email',254))).first()
        if check_password_hash(user.password if user else dummy, request.form.get('password','')) and user and user.active:
            session.clear()
            session.update(uid=user.id, version=user.version)
            session.permanent = True
            return redirect('/')
        flash('Sign-in failed. Check your credentials or contact the placement office.')
    return render_template('auth.html')

@app.post('/logout')
def logout():
    session.clear()
    return redirect('/login')

@app.get('/')
def dashboard():
    u = g.user
    pages = ['Overview','Drives','Applications','Announcements','Profile']
    companies = []
    members = []
    drives = Drive.query
    apps = Application.query
    if u.role=='Officer':
        pages.insert(3,'Directory')
        companies = Account.query.filter_by(role='Company',active=True).all()
        members = Account.query.filter(Account.role!='Officer').order_by(Account.id.desc()).all()
    elif u.role=='Company':
        drives = drives.filter_by(owner=u.id)
        apps = apps.join(Drive).filter(Drive.owner==u.id)
    else:
        drives = drives.join(Account).filter(Account.active.is_(True), Drive.enabled.is_(True),Drive.deadline>=today())
        apps = apps.filter_by(applicant=u.id)
    page = request.args.get('page','Overview')
    if page not in pages:
        abort(403)
    jobs = drives.order_by(Drive.deadline).all()
    records = apps.order_by(Application.id.desc()).all()
    return render_template('portal.html', pages=pages, page=page, jobs=jobs, records=records,
        applied={a.drive_id:a.status for a in records}, members=members, companies=companies,
        notices=Notice.query.order_by(Notice.id.desc()).all(), branches=BRANCHES,
        stages=STAGES, today=today(), u=u)

def require(*roles):
    if g.user.role not in roles:
        abort(403)

@app.post('/action/<task>', defaults={'key':0})
@app.post('/action/<task>/<int:key>')
def action(task,key):
    u = g.user
    page = 'Drives'
    if task=='apply':
        require('Student')
        job = db.get_or_404(Drive,key,with_for_update=True)
        if not job.eligible(u):
            abort(403)
        db.session.add(Application(applicant=u.id,drive_id=key))
        page = 'Applications'
    elif task=='status':
        require('Company','Officer')
        record = db.get_or_404(Application,key)
        if u.role=='Company' and record.drive.owner!=u.id:
            abort(403)
        record.status = choice('status',STAGES)
        page = 'Applications'
    elif task=='drive':
        require('Company','Officer')
        owner = u if u.role=='Company' else db.get_or_404(Account,int(field('owner')))
        deadline = date.fromisoformat(field('deadline'))
        if owner.role!='Company' or not owner.active or deadline<today():
            raise ValueError
        db.session.add(Drive(owner=owner.id,title=field('title'),city=field('city'),
            salary=number('salary',99999),minimum=number('minimum'),deadline=deadline,
            branch=choice('branch',['All']+BRANCHES),description=field('description',3000)))
    elif task=='toggle':
        require('Company','Officer')
        job = db.get_or_404(Drive,key,with_for_update=True)
        if u.role=='Company' and job.owner!=u.id:
            abort(403)
        job.enabled = not job.enabled
    elif task=='notice':
        require('Officer')
        db.session.add(Notice(body=field('body',1500)))
        page = 'Announcements'
    elif task=='remove':
        require('Officer')
        db.session.delete(db.get_or_404(Notice,key))
        page = 'Announcements'
    elif task in ('verify','access','edit'):
        require('Officer')
        member = db.get_or_404(Account,key)
        if member.role=='Officer':
            abort(403)
        if task=='access':
            member.active = not member.active
            member.version += 1
        elif task=='verify' and member.role=='Student':
            member.approved = True
        elif task=='edit':
            member.name = field('name')
            if member.role=='Student':
                academics(member)
                member.approved = False
        else:
            abort(403)
        page = 'Directory'
    elif task=='profile':
        u.bio = request.form.get('bio','').strip()[:1500]
        page = 'Profile'
    elif task=='password':
        if not check_password_hash(u.password,request.form.get('current','')):
            flash('Current password is incorrect.')
            return redirect('/?page=Profile')
        u.password = hash_password(request.form.get('password',''))
        u.version += 1
        session.clear()
        db.session.commit()
        return redirect('/login')
    else:
        abort(404)
    db.session.commit()
    flash('Changes saved.')
    return redirect(url_for('dashboard',page=page))

@app.cli.command('account')
@click.argument('role', type=click.Choice(['Officer','Company','Student']))
@click.argument('address')
@click.option('--name')
@click.password_option()
def manage(role,address,name,password):
    """Provision staff or recruiters, or reset an existing account password."""
    try:
        address = email(address)
        hashed = hash_password(password)
    except ValueError:
        raise click.ClickException('Enter a valid email and a 12–128 character password.')
    user = Account.query.filter_by(email=address).first()
    if user:
        if user.role!=role or not click.confirm('Reset this account password and revoke existing sessions?'):
            raise click.Abort()
        user.version += 1
        user.password = hashed
    elif role!='Student' and name and 0<len(name.strip())<=100:
        db.session.add(Account(role=role,name=name.strip(),email=address,password=hashed))
    else:
        raise click.ClickException('Supply --name for new staff or companies. Students register online.')
    db.session.commit()
    click.echo('Account saved.')

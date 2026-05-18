import os
from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, abort
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import desc

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'change-this-secret-key-in-production')

# Default to local SQLite so it runs out of the box. On Render, set DATABASE_URL.
default_db = 'sqlite:///' + os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sarkari.db')
db_url = os.environ.get('DATABASE_URL', default_db)
if db_url.startswith('postgres://'):
    db_url = db_url.replace('postgres://', 'postgresql://', 1)
app.config['SQLALCHEMY_DATABASE_URI'] = db_url
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

CATEGORIES = [
    ('latest_jobs', 'Latest Jobs'),
    ('result', 'Result'),
    ('admit_card', 'Admit Card'),
    ('answer_key', 'Answer Key'),
    ('syllabus', 'Syllabus'),
    ('admission', 'Admission'),
]
CATEGORY_DICT = dict(CATEGORIES)

# Hidden admin URL prefix (not linked anywhere on the public site)
ADMIN_PREFIX = '/secure-panel-9f3a'


class Admin(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)


class Post(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(300), nullable=False)
    category = db.Column(db.String(50), nullable=False, index=True)
    link = db.Column(db.String(500), nullable=False)
    description = db.Column(db.Text, default='')
    priority = db.Column(db.Integer, default=0, index=True)
    is_active = db.Column(db.Boolean, default=True)
    is_new = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


def login_required(f):
    @wraps(f)
    def wrap(*a, **kw):
        if not session.get('admin_id'):
            return redirect(url_for('admin_login'))
        return f(*a, **kw)
    return wrap


@app.context_processor
def inject_globals():
    return {'CATEGORIES': CATEGORIES, 'CATEGORY_DICT': CATEGORY_DICT, 'now': datetime.utcnow()}


# ---------- PUBLIC ----------
@app.route('/')
def home():
    data = {}
    for key, _ in CATEGORIES:
        data[key] = Post.query.filter_by(category=key, is_active=True)\
            .order_by(desc(Post.priority), desc(Post.created_at)).limit(15).all()
    return render_template('home.html', data=data)


@app.route('/category/<cat>')
def category(cat):
    if cat not in CATEGORY_DICT:
        abort(404)
    posts = Post.query.filter_by(category=cat, is_active=True)\
        .order_by(desc(Post.priority), desc(Post.created_at)).all()
    return render_template('category.html', posts=posts, cat=cat, title=CATEGORY_DICT[cat])


@app.route('/post/<int:pid>')
def post_detail(pid):
    p = Post.query.get_or_404(pid)
    return render_template('post.html', p=p)


# ---------- ADMIN (hidden) ----------
@app.route(ADMIN_PREFIX + '/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        u = request.form.get('username', '').strip()
        p = request.form.get('password', '')
        admin = Admin.query.filter_by(username=u).first()
        if admin and check_password_hash(admin.password_hash, p):
            session['admin_id'] = admin.id
            session['admin_user'] = admin.username
            return redirect(url_for('admin_dashboard'))
        flash('Invalid credentials', 'error')
    return render_template('admin_login.html')


@app.route(ADMIN_PREFIX + '/logout')
def admin_logout():
    session.clear()
    return redirect(url_for('admin_login'))


@app.route(ADMIN_PREFIX + '/')
@login_required
def admin_dashboard():
    posts = Post.query.order_by(desc(Post.created_at)).all()
    return render_template('admin_dashboard.html', posts=posts)


@app.route(ADMIN_PREFIX + '/add', methods=['GET', 'POST'])
@login_required
def admin_add():
    if request.method == 'POST':
        p = Post(
            title=request.form['title'].strip(),
            category=request.form['category'],
            link=request.form['link'].strip(),
            description=request.form.get('description', '').strip(),
            priority=int(request.form.get('priority') or 0),
            is_active=bool(request.form.get('is_active')),
            is_new=bool(request.form.get('is_new')),
        )
        db.session.add(p); db.session.commit()
        flash('Post added', 'success')
        return redirect(url_for('admin_dashboard'))
    return render_template('admin_form.html', p=None)


@app.route(ADMIN_PREFIX + '/edit/<int:pid>', methods=['GET', 'POST'])
@login_required
def admin_edit(pid):
    p = Post.query.get_or_404(pid)
    if request.method == 'POST':
        p.title = request.form['title'].strip()
        p.category = request.form['category']
        p.link = request.form['link'].strip()
        p.description = request.form.get('description', '').strip()
        p.priority = int(request.form.get('priority') or 0)
        p.is_active = bool(request.form.get('is_active'))
        p.is_new = bool(request.form.get('is_new'))
        db.session.commit()
        flash('Post updated', 'success')
        return redirect(url_for('admin_dashboard'))
    return render_template('admin_form.html', p=p)


@app.route(ADMIN_PREFIX + '/delete/<int:pid>', methods=['POST'])
@login_required
def admin_delete(pid):
    p = Post.query.get_or_404(pid)
    db.session.delete(p); db.session.commit()
    flash('Post deleted', 'success')
    return redirect(url_for('admin_dashboard'))


@app.route(ADMIN_PREFIX + '/toggle/<int:pid>', methods=['POST'])
@login_required
def admin_toggle(pid):
    p = Post.query.get_or_404(pid)
    p.is_active = not p.is_active; db.session.commit()
    return redirect(url_for('admin_dashboard'))


@app.route(ADMIN_PREFIX + '/change-password', methods=['GET', 'POST'])
@login_required
def admin_change_password():
    admin = Admin.query.get(session['admin_id'])
    if request.method == 'POST':
        if not check_password_hash(admin.password_hash, request.form['old_password']):
            flash('Old password incorrect', 'error')
        else:
            admin.password_hash = generate_password_hash(request.form['new_password'])
            db.session.commit()
            flash('Password updated', 'success')
            return redirect(url_for('admin_dashboard'))
    return render_template('admin_change_password.html')


SEED_POSTS = [
    # Latest Jobs
    ('latest_jobs', 'SSC CGL 2026 Online Form - 17000+ Posts', 'https://ssc.gov.in', 100,
     'Staff Selection Commission Combined Graduate Level Examination 2026. Online application open for Group B and Group C posts across various central government departments. Apply before the last date.'),
    ('latest_jobs', 'UPSC Civil Services (IAS/IPS) 2026 Notification', 'https://upsc.gov.in', 95,
     'Union Public Service Commission Civil Services Preliminary Examination 2026. Total vacancies announced for IAS, IPS, IFS and other allied services.'),
    ('latest_jobs', 'RRB NTPC 2026 Recruitment - 11558 Posts', 'https://www.rrbcdg.gov.in', 90,
     'Railway Recruitment Board Non-Technical Popular Categories 2026 recruitment notification released for Graduate and Undergraduate posts.'),
    ('latest_jobs', 'IBPS PO 2026 Probationary Officer Online Form', 'https://www.ibps.in', 85,
     'IBPS PO/MT XV recruitment for Probationary Officer posts in participating public sector banks. CRP-PO/MT-XV notification.'),
    ('latest_jobs', 'Indian Army Agniveer Recruitment 2026', 'https://joinindianarmy.nic.in', 80,
     'Agnipath Scheme - Recruitment of Agniveer in Indian Army. Online registration open for all states.'),
    ('latest_jobs', 'Bihar Police Constable 2026 Online Form', 'https://csbc.bihar.gov.in', 75,
     'Central Selection Board of Constables, Bihar. Recruitment for constable posts in Bihar Police, BMP, SIRB and BSISF.'),
    ('latest_jobs', 'UP Police Constable 2026 Notification', 'https://uppbpb.gov.in', 70,
     'Uttar Pradesh Police Recruitment and Promotion Board - Civil Police Constable direct recruitment 2026.'),

    # Result
    ('result', 'SSC GD Constable 2025 Final Result', 'https://ssc.gov.in/results', 100,
     'Staff Selection Commission has released the final result for General Duty Constable in CAPFs, NIA, SSF and Rifleman in Assam Rifles.'),
    ('result', 'UPSC CSE 2025 Mains Result Declared', 'https://upsc.gov.in', 95,
     'Civil Services (Main) Examination 2025 result released. Qualified candidates eligible for Personality Test (Interview).'),
    ('result', 'RRB Group D Level 1 Result 2025', 'https://www.rrbcdg.gov.in', 90,
     'Railway Recruitment Board Group D Level-1 CBT result with marks released zone-wise on official RRB websites.'),
    ('result', 'IBPS Clerk Mains 2025 Result Out', 'https://www.ibps.in', 85, ''),
    ('result', 'CTET December 2025 Result Released', 'https://ctet.nic.in', 80, ''),
    ('result', 'Bihar STET 2025 Result Declared', 'https://www.bsebstet.com', 75, ''),

    # Admit Card
    ('admit_card', 'SSC CHSL 2026 Tier-I Admit Card', 'https://ssc.gov.in', 100,
     'Combined Higher Secondary Level Tier-I Computer Based Examination admit card available for download region-wise.'),
    ('admit_card', 'UPSC NDA & NA (I) 2026 Admit Card', 'https://upsc.gov.in', 95, ''),
    ('admit_card', 'IBPS RRB Officer Scale-I Mains Admit Card', 'https://www.ibps.in', 90, ''),
    ('admit_card', 'Railway RPF Constable CBT Admit Card 2026', 'https://www.rrbcdg.gov.in', 85, ''),
    ('admit_card', 'CSIR UGC NET 2026 Admit Card Download', 'https://csirnet.nta.ac.in', 80, ''),
    ('admit_card', 'JEE Main 2026 Session 1 Admit Card', 'https://jeemain.nta.ac.in', 75, ''),

    # Answer Key
    ('answer_key', 'SSC MTS 2025 Final Answer Key Released', 'https://ssc.gov.in', 100, ''),
    ('answer_key', 'UPSC CSE Prelims 2025 Official Answer Key', 'https://upsc.gov.in', 95, ''),
    ('answer_key', 'RRB ALP CBT-1 Answer Key 2025', 'https://www.rrbcdg.gov.in', 90, ''),
    ('answer_key', 'NEET UG 2025 Final Answer Key', 'https://neet.nta.nic.in', 85, ''),
    ('answer_key', 'UGC NET December 2025 Answer Key', 'https://ugcnet.nta.ac.in', 80, ''),
    ('answer_key', 'CUET UG 2025 Provisional Answer Key', 'https://cuet.samarth.ac.in', 75, ''),

    # Syllabus
    ('syllabus', 'SSC CGL 2026 Tier-I & Tier-II Syllabus PDF', 'https://ssc.gov.in', 100,
     'Detailed subject-wise syllabus and exam pattern for SSC CGL 2026 Tier-I (General Intelligence, GK, Quantitative Aptitude, English) and Tier-II.'),
    ('syllabus', 'UPSC IAS Prelims & Mains Syllabus 2026', 'https://upsc.gov.in', 95, ''),
    ('syllabus', 'RRB NTPC 2026 Syllabus & Exam Pattern', 'https://www.rrbcdg.gov.in', 90, ''),
    ('syllabus', 'IBPS PO 2026 Prelims & Mains Syllabus', 'https://www.ibps.in', 85, ''),
    ('syllabus', 'CTET 2026 Paper-I & Paper-II Syllabus', 'https://ctet.nic.in', 80, ''),
    ('syllabus', 'Bihar Police Constable Syllabus 2026', 'https://csbc.bihar.gov.in', 75, ''),

    # Admission
    ('admission', 'CUET UG 2026 Online Registration Open', 'https://cuet.samarth.ac.in', 100,
     'Common University Entrance Test for Undergraduate admissions in central universities and participating institutions.'),
    ('admission', 'JEE Main 2026 Session 1 Application Form', 'https://jeemain.nta.ac.in', 95, ''),
    ('admission', 'NEET UG 2026 Online Form Available', 'https://neet.nta.nic.in', 90, ''),
    ('admission', 'AIIMS PG January 2026 Admission', 'https://www.aiimsexams.ac.in', 85, ''),
    ('admission', 'IGNOU January 2026 Admission Open', 'https://ignou.ac.in', 80, ''),
    ('admission', 'DU UG Admission 2026 via CUET', 'https://admission.uod.ac.in', 75, ''),
]


def init_db():
    with app.app_context():
        db.create_all()
        if not Admin.query.first():
            u = os.environ.get('ADMIN_USERNAME', 'admin')
            p = os.environ.get('ADMIN_PASSWORD', 'admin123')
            db.session.add(Admin(username=u, password_hash=generate_password_hash(p)))
            db.session.commit()
            print(f'[init] Default admin created: {u} / {p}')

        if Post.query.count() == 0:
            for cat, title, link, pri, desc_text in SEED_POSTS:
                db.session.add(Post(category=cat, title=title, link=link,
                                    priority=pri, description=desc_text,
                                    is_active=True, is_new=True))
            db.session.commit()
            print(f'[init] Seeded {len(SEED_POSTS)} posts')


@app.errorhandler(404)
def nf(e):
    return render_template('404.html'), 404


# Initialize on import (works under gunicorn) and on direct run
init_db()


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)), debug=True)

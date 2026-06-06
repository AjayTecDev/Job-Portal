from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, send_from_directory
import sqlite3
import os
import hashlib
import random
import string
from datetime import datetime
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = 'jobportal_secret_2024'

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, 'database.db')
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'uploads', 'resumes')
ALLOWED_EXTENSIONS = {'pdf', 'doc', 'docx'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 5 * 1024 * 1024

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def generate_unique_id():
    """Generate a unique application ID like HD-2024-00042"""
    year = datetime.now().year
    suffix = ''.join(random.choices(string.digits, k=5))
    return f"HD-{year}-{suffix}"

def init_db():
    conn = get_db()
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS admins (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS jobs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        company TEXT NOT NULL,
        location TEXT NOT NULL,
        salary TEXT,
        job_type TEXT NOT NULL,
        description TEXT,
        requirements TEXT,
        is_active INTEGER DEFAULT 1,
        posted_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS applicants (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        unique_id TEXT UNIQUE,
        job_id INTEGER,
        full_name TEXT NOT NULL,
        mobile TEXT NOT NULL,
        email TEXT NOT NULL,
        qualification TEXT,
        location TEXT,
        gender TEXT,
        age INTEGER,
        resume_filename TEXT,
        status TEXT DEFAULT 'Applied',
        applied_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        hired_date TIMESTAMP,
        FOREIGN KEY (job_id) REFERENCES jobs(id)
    )''')
    # Add unique_id column if upgrading existing db
    try:
        c.execute("ALTER TABLE applicants ADD COLUMN unique_id TEXT UNIQUE")
    except:
        pass
    # Default admin
    c.execute("INSERT OR IGNORE INTO admins (username, password) VALUES (?, ?)",
              ('admin', hash_password('admin123')))
    # Sample jobs
    c.execute("SELECT COUNT(*) FROM jobs")
    if c.fetchone()[0] == 0:
        jobs = [
            ('Senior Python Developer', 'TechCorp India', 'Bangalore', '₹15-25 LPA', 'Full-time',
             'We are looking for an experienced Python developer to join our backend team.',
             'Python, Django, REST APIs, 3+ years experience', 1),
            ('UI/UX Designer', 'Creative Studio', 'Mumbai', '₹8-12 LPA', 'Full-time',
             'Design beautiful user interfaces for our product suite.',
             'Figma, Adobe XD, HTML/CSS, 2+ years', 1),
            ('Data Analyst', 'DataDriven Co', 'Hyderabad', '₹10-18 LPA', 'Full-time',
             'Analyze large datasets and derive actionable insights.',
             'Python, SQL, Tableau, Statistics, 2+ years', 1),
            ('DevOps Engineer', 'CloudBase Ltd', 'Pune', '₹18-28 LPA', 'Full-time',
             'Manage CI/CD pipelines and cloud infrastructure.',
             'AWS, Docker, Kubernetes, Jenkins, 4+ years', 0),
            ('React Frontend Developer', 'WebWorks', 'Remote', '₹12-20 LPA', 'Full-time',
             'Build responsive web applications using React.',
             'React, TypeScript, Redux, CSS, 2+ years', 1),
        ]
        for j in jobs:
            c.execute("INSERT INTO jobs (title, company, location, salary, job_type, description, requirements, is_active) VALUES (?,?,?,?,?,?,?,?)", j)
        # Sample applicants with unique IDs
        applicants = [
            (1, 'Rahul Sharma',  '9876543210', 'rahul@email.com',  'B.Tech CS',   'Bangalore', 'Male',   26, None, 'Hired'),
            (1, 'Priya Patel',   '9988776655', 'priya@email.com',  'MCA',         'Chennai',   'Female', 24, None, 'Under Review'),
            (2, 'Aditya Kumar',  '9123456789', 'aditya@email.com', 'B.Des',       'Mumbai',    'Male',   25, None, 'Applied'),
            (3, 'Sneha Reddy',   '9234567890', 'sneha@email.com',  'M.Sc Stats',  'Hyderabad', 'Female', 23, None, 'Hired'),
            (1, 'Mohammed Ali',  '9345678901', 'ali@email.com',    'B.Tech IT',   'Delhi',     'Male',   27, None, 'Rejected'),
            (5, 'Kavitha Nair',  '9456789012', 'kavitha@email.com','B.Tech CS',   'Kochi',     'Female', 22, None, 'Under Review'),
            (2, 'Deepak Joshi',  '9567890123', 'deepak@email.com', 'B.Des ID',    'Ahmedabad', 'Male',   28, None, 'Applied'),
            (3, 'Ananya Singh',  '9678901234', 'ananya@email.com', 'B.Sc Math',   'Jaipur',    'Female', 25, None, 'Applied'),
        ]
        for a in applicants:
            uid = generate_unique_id()
            hired_date = datetime.now().strftime('%Y-%m-%d %H:%M:%S') if a[9] == 'Hired' else None
            c.execute("""INSERT INTO applicants
                (unique_id, job_id, full_name, mobile, email, qualification, location, gender, age, resume_filename, status, hired_date)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                (uid, a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7], a[8], a[9], hired_date))
    conn.commit()
    conn.close()

def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'admin_id' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated

# ─── AUTH ────────────────────────────────────────────────────────
@app.route('/')
def index():
    return render_template('login.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'admin_id' in session:
        return redirect(url_for('dashboard'))
    show_modal = False
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()
        conn = get_db()
        admin = conn.execute("SELECT * FROM admins WHERE username=? AND password=?",
                             (username, hash_password(password))).fetchone()
        conn.close()
        if admin:
            session['admin_id'] = admin['id']
            session['admin_username'] = admin['username']
            flash('Welcome back!', 'success')
            return redirect(url_for('dashboard'))
        flash('Invalid credentials. Try admin / admin123', 'danger')
        show_modal = True
    return render_template('login.html', show_admin_modal=show_modal)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

# ─── DASHBOARD ───────────────────────────────────────────────────
@app.route('/dashboard')
@login_required
def dashboard():
    conn = get_db()
    stats = {
        'total_jobs': conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0],
        'total_applicants': conn.execute("SELECT COUNT(*) FROM applicants").fetchone()[0],
        'hired': conn.execute("SELECT COUNT(*) FROM applicants WHERE status='Hired'").fetchone()[0],
        'active_jobs': conn.execute("SELECT COUNT(*) FROM jobs WHERE is_active=1").fetchone()[0],
        'under_review': conn.execute("SELECT COUNT(*) FROM applicants WHERE status='Under Review'").fetchone()[0],
        'rejected': conn.execute("SELECT COUNT(*) FROM applicants WHERE status='Rejected'").fetchone()[0],
    }
    recent_applicants = conn.execute("""
        SELECT a.*, j.title as job_title FROM applicants a
        LEFT JOIN jobs j ON a.job_id = j.id
        ORDER BY a.applied_date DESC LIMIT 6
    """).fetchall()
    recent_jobs = conn.execute("SELECT * FROM jobs ORDER BY posted_date DESC LIMIT 5").fetchall()
    conn.close()
    return render_template('dashboard.html', stats=stats,
                           recent_applicants=recent_applicants, recent_jobs=recent_jobs)

# ─── JOBS ────────────────────────────────────────────────────────
@app.route('/jobs')
@login_required
def jobs():
    conn = get_db()
    all_jobs = conn.execute("""
        SELECT j.*, COUNT(a.id) as applicant_count
        FROM jobs j LEFT JOIN applicants a ON j.id = a.job_id
        GROUP BY j.id ORDER BY j.posted_date DESC
    """).fetchall()
    conn.close()
    return render_template('jobs.html', jobs=all_jobs)

@app.route('/jobs/add', methods=['GET', 'POST'])
@login_required
def add_job():
    if request.method == 'POST':
        data = (
            request.form['title'], request.form['company'],
            request.form['location'], request.form.get('salary', ''),
            request.form['job_type'], request.form.get('description', ''),
            request.form.get('requirements', ''),
            1 if request.form.get('is_active') else 0
        )
        conn = get_db()
        conn.execute("INSERT INTO jobs (title,company,location,salary,job_type,description,requirements,is_active) VALUES (?,?,?,?,?,?,?,?)", data)
        conn.commit()
        conn.close()
        flash('Job posted successfully!', 'success')
        return redirect(url_for('jobs'))
    return render_template('job_form.html', job=None, action='Add')

@app.route('/jobs/edit/<int:job_id>', methods=['GET', 'POST'])
@login_required
def edit_job(job_id):
    conn = get_db()
    job = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
    if not job:
        conn.close()
        flash('Job not found.', 'danger')
        return redirect(url_for('jobs'))
    if request.method == 'POST':
        conn.execute("""UPDATE jobs SET title=?,company=?,location=?,salary=?,
                        job_type=?,description=?,requirements=?,is_active=? WHERE id=?""",
                     (request.form['title'], request.form['company'],
                      request.form['location'], request.form.get('salary', ''),
                      request.form['job_type'], request.form.get('description', ''),
                      request.form.get('requirements', ''),
                      1 if request.form.get('is_active') else 0, job_id))
        conn.commit()
        conn.close()
        flash('Job updated successfully!', 'success')
        return redirect(url_for('jobs'))
    conn.close()
    return render_template('job_form.html', job=job, action='Edit')

@app.route('/jobs/delete/<int:job_id>', methods=['POST'])
@login_required
def delete_job(job_id):
    conn = get_db()
    conn.execute("DELETE FROM jobs WHERE id=?", (job_id,))
    conn.execute("DELETE FROM applicants WHERE job_id=?", (job_id,))
    conn.commit()
    conn.close()
    flash('Job deleted.', 'warning')
    return redirect(url_for('jobs'))

@app.route('/jobs/toggle/<int:job_id>', methods=['POST'])
@login_required
def toggle_job(job_id):
    conn = get_db()
    job = conn.execute("SELECT is_active FROM jobs WHERE id=?", (job_id,)).fetchone()
    if job:
        conn.execute("UPDATE jobs SET is_active=? WHERE id=?", (0 if job['is_active'] else 1, job_id))
        conn.commit()
    conn.close()
    return redirect(url_for('jobs'))

# ─── APPLY (Public) ───────────────────────────────────────────────
@app.route('/apply', methods=['GET', 'POST'])
def apply():
    conn = get_db()
    active_jobs = conn.execute("SELECT id, title, company FROM jobs WHERE is_active=1").fetchall()
    new_uid = None
    if request.method == 'POST':
        resume_filename = None
        if 'resume' in request.files:
            file = request.files['resume']
            if file and file.filename and allowed_file(file.filename):
                resume_filename = secure_filename(f"{datetime.now().strftime('%Y%m%d%H%M%S')}_{file.filename}")
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], resume_filename))
        # Generate unique ID
        uid = generate_unique_id()
        # Ensure uniqueness
        while conn.execute("SELECT id FROM applicants WHERE unique_id=?", (uid,)).fetchone():
            uid = generate_unique_id()
        conn.execute("""INSERT INTO applicants
            (unique_id, job_id, full_name, mobile, email, qualification, location, gender, age, resume_filename)
            VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (uid, request.form.get('job_id'), request.form['full_name'],
             request.form['mobile'], request.form['email'],
             request.form.get('qualification', ''), request.form.get('location', ''),
             request.form.get('gender', ''), request.form.get('age', 0),
             resume_filename))
        conn.commit()
        conn.close()
        new_uid = uid
        return render_template('apply.html', jobs=active_jobs, new_uid=new_uid)
    conn.close()
    return render_template('apply.html', jobs=active_jobs, new_uid=None)

# ─── STATUS CHECK (Public) ────────────────────────────────────────
@app.route('/status', methods=['GET', 'POST'])
def status():
    applicant = None
    error = None
    query_id = None
    if request.method == 'POST':
        query_id = request.form.get('app_id', '').strip()
        if query_id:
            conn = get_db()
            applicant = conn.execute("""
                SELECT a.*, j.title as job_title, j.company
                FROM applicants a LEFT JOIN jobs j ON a.job_id = j.id
                WHERE a.unique_id=?
            """, (query_id,)).fetchone()
            conn.close()
            if not applicant:
                error = f'No application found with ID "{query_id}". Please check and try again.'
        else:
            error = 'Please enter your Application ID.'
    return render_template('status.html', applicant=applicant, error=error, query_id=query_id)

# ─── APPLICANTS / HIRING ─────────────────────────────────────────
@app.route('/applicants')
@login_required
def applicants():
    conn = get_db()
    search = request.args.get('search', '').strip()
    job_filter = request.args.get('job_filter', '')
    status_filter = request.args.get('status_filter', '')
    query = """SELECT a.*, j.title as job_title, j.company
               FROM applicants a LEFT JOIN jobs j ON a.job_id = j.id WHERE 1=1"""
    params = []
    if search:
        query += " AND (a.full_name LIKE ? OR a.mobile LIKE ? OR a.email LIKE ? OR j.title LIKE ? OR a.unique_id LIKE ?)"
        params += [f'%{search}%'] * 5
    if job_filter:
        query += " AND a.job_id=?"
        params.append(job_filter)
    if status_filter:
        query += " AND a.status=?"
        params.append(status_filter)
    query += " ORDER BY a.applied_date DESC"
    all_applicants = conn.execute(query, params).fetchall()
    all_jobs = conn.execute("SELECT id, title FROM jobs ORDER BY title").fetchall()
    conn.close()
    return render_template('applicants.html', applicants=all_applicants,
                           jobs=all_jobs, search=search,
                           job_filter=job_filter, status_filter=status_filter)

@app.route('/applicants/<int:app_id>/action', methods=['POST'])
@login_required
def applicant_action(app_id):
    action = request.form.get('action')
    conn = get_db()
    if action == 'hire':
        conn.execute("UPDATE applicants SET status='Hired', hired_date=? WHERE id=?",
                     (datetime.now().strftime('%Y-%m-%d %H:%M:%S'), app_id))
        flash('Candidate hired!', 'success')
    elif action == 'reject':
        conn.execute("UPDATE applicants SET status='Rejected' WHERE id=?", (app_id,))
        flash('Applicant rejected.', 'warning')
    elif action == 'review':
        conn.execute("UPDATE applicants SET status='Under Review' WHERE id=?", (app_id,))
        flash('Moved to Under Review.', 'info')
    elif action == 'delete':
        app_data = conn.execute("SELECT resume_filename FROM applicants WHERE id=?", (app_id,)).fetchone()
        if app_data and app_data['resume_filename']:
            try:
                os.remove(os.path.join(app.config['UPLOAD_FOLDER'], app_data['resume_filename']))
            except: pass
        conn.execute("DELETE FROM applicants WHERE id=?", (app_id,))
        flash('Applicant deleted.', 'danger')
    conn.commit()
    conn.close()
    return redirect(request.referrer or url_for('applicants'))

@app.route('/applicants/<int:app_id>/details')
@login_required
def applicant_details(app_id):
    conn = get_db()
    applicant = conn.execute("""
        SELECT a.*, j.title as job_title, j.company, j.location as job_location
        FROM applicants a LEFT JOIN jobs j ON a.job_id = j.id WHERE a.id=?
    """, (app_id,)).fetchone()
    conn.close()
    if not applicant:
        return jsonify({'error': 'Not found'}), 404
    return jsonify(dict(applicant))

# ─── HIRED ────────────────────────────────────────────────────────
@app.route('/hired')
@login_required
def hired():
    conn = get_db()
    hired_list = conn.execute("""
        SELECT a.*, j.title as job_title, j.company, j.location as job_location
        FROM applicants a LEFT JOIN jobs j ON a.job_id = j.id
        WHERE a.status='Hired' ORDER BY a.hired_date DESC
    """).fetchall()
    conn.close()
    return render_template('hired.html', hired=hired_list)

@app.route('/hired/export')
@login_required
def export_hired():
    conn = get_db()
    hired_list = conn.execute("""
        SELECT a.unique_id, a.full_name, a.email, a.mobile, a.qualification, a.location,
               a.gender, a.age, j.title as job_title, j.company, a.hired_date
        FROM applicants a LEFT JOIN jobs j ON a.job_id = j.id
        WHERE a.status='Hired' ORDER BY a.hired_date DESC
    """).fetchall()
    conn.close()
    import csv, io
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['Application ID', 'Name', 'Email', 'Mobile', 'Qualification', 'Location',
                     'Gender', 'Age', 'Job Title', 'Company', 'Hired Date'])
    for h in hired_list:
        writer.writerow(list(h))
    from flask import Response
    return Response(output.getvalue(), mimetype='text/csv',
                    headers={'Content-Disposition': 'attachment;filename=hired_candidates.csv'})

@app.route('/uploads/resumes/<filename>')
@login_required
def serve_resume(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

if __name__ == '__main__':
    init_db()
    app.run(debug=True, port=5000)

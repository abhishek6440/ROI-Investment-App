from flask import Flask, render_template, request, redirect, url_for, flash, send_file
import pandas as pd
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin, login_user, LoginManager, login_required, logout_user, current_user
from datetime import datetime

app = Flask(__name__)
app.config['SECRET_KEY'] = 'secretkey123'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'

db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# --- MODELS ---
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(150), nullable=False)
    balance = db.Column(db.Float, default=0.0)
    referral_code = db.Column(db.String(50), unique=True)
    referred_by = db.Column(db.Integer, nullable=True)
    is_admin = db.Column(db.Boolean, default=False) # 👇 NAYA COLUMN (Identity Card)

class Investment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    amount = db.Column(db.Float)
    daily_roi = db.Column(db.Float)
    active = db.Column(db.Boolean, default=True)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# --- ROUTES ---
@app.route('/')
def home():
    return render_template('index.html')

@app.route('/register', methods=['POST'])
def register():
    username = request.form.get('username')
    password = request.form.get('password')
    ref_code_input = request.form.get('ref_code')

    if User.query.filter_by(username=username).first():
        return "User already exists!"
    
    # 👇 ADMIN TRICK: Agar naam 'Admin' hai, to power de do
    is_admin_role = False
    if username == 'Admin': 
        is_admin_role = True

    upline_id = None
    if ref_code_input:
        upline = User.query.filter_by(referral_code=ref_code_input).first()
        if upline:
            upline_id = upline.id
    
    new_user = User(username=username, password=password, referral_code=username, referred_by=upline_id, is_admin=is_admin_role)
    db.session.add(new_user)
    db.session.commit()
    return redirect(url_for('home'))

@app.route('/login', methods=['POST'])
def login():
    username = request.form.get('username')
    password = request.form.get('password')
    user = User.query.filter_by(username=username).first()
    
    if user and user.password == password:
        login_user(user)
        # 👇 TRAFFIC POLICE LOGIC 👇
        if user.is_admin:
            return redirect(url_for('admin_panel')) # Boss ke cabin me jao
        else:
            return redirect(url_for('dashboard')) # Normal user area
            
    return "Login Failed"

@app.route('/dashboard')
@login_required
def dashboard():
    my_investments = Investment.query.filter_by(user_id=current_user.id).all()
    return render_template('dashboard.html', user=current_user, investments=my_investments)

# --- 👇 NEW: ADMIN PANEL ROUTE 👇 ---
@app.route('/admin')
@login_required
def admin_panel():
    # Security Check: Gatekeeper
    if not current_user.is_admin:
        return "<h1>BHAG JAO! Not Allowed. ❌</h1>"
    
    # Admin ko sab dikhega
    all_users = User.query.all()
    total_users = len(all_users)
    return render_template('admin.html', user=current_user, all_users=all_users, total_users=total_users)

@app.route('/add_money', methods=['POST'])
@login_required
def add_money():
    amount = float(request.form.get('amount'))
    current_user.balance += amount
    db.session.commit()
    return redirect(url_for('dashboard'))

@app.route('/invest', methods=['POST'])
@login_required
def invest():
    amount = float(request.form.get('amount'))
    if current_user.balance >= amount:
        current_user.balance -= amount
        roi = amount * 0.05 
        new_inv = Investment(user_id=current_user.id, amount=amount, daily_roi=roi)
        db.session.add(new_inv)
        if current_user.referred_by:
            upline = User.query.get(current_user.referred_by)
            upline.balance += (amount * 0.20)
        db.session.commit()
    else:
        return "Balance Low"
    return redirect(url_for('dashboard'))

# 👇 ROI Button ab Admin Panel par hoga
@app.route('/trigger_roi')
@login_required
def trigger_roi():
    if not current_user.is_admin:
        return "Not Allowed"
        
    all_investments = Investment.query.filter_by(active=True).all()
    count = 0
    for inv in all_investments:
        user = User.query.get(inv.user_id)
        user.balance += inv.daily_roi
        count += 1
    db.session.commit()
    # Wapis admin panel par bhejo
    return redirect(url_for('admin_panel'))

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('home'))
# --- 👇 DATA ANALYST SPECIAL: EXPORT TO CSV 👇 ---
@app.route('/download_report')
@login_required
def download_report():
    # 1. Security Check
    if not current_user.is_admin:
        return "Bhag Jao! Not Allowed."
    
    # 2. Database se data nikalo
    users = User.query.all()
    
    # 3. Data ko Python List me convert करो
    data = []
    for u in users:
        data.append({
            'User ID': u.id,
            'Username': u.username,
            'Balance': u.balance,
            'Referral Code': u.referral_code,
            'Role': 'Admin' if u.is_admin else 'User'
        })
    
    # 4. Pandas ka Jaadoo (DataFrame banana)
    df = pd.DataFrame(data)
    
    # 5. CSV File save karo
    filename = 'Monthly_Report.csv'
    df.to_csv(filename, index=False)
    
    # 6. User ko file bhej do (Download)
    return send_file(filename, as_attachment=True)
if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
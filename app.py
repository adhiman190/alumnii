from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-change-this-in-production'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///alumni_meet.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

class Alumni(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    batch_year = db.Column(db.Integer, nullable=False)
    phone = db.Column(db.String(15))
    registrations = db.relationship('Registration', backref='alumni', lazy=True)

class Event(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    event_date = db.Column(db.DateTime, nullable=False)
    venue = db.Column(db.String(200), nullable=False)
    category = db.Column(db.String(50), default='General')
    max_attendees = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    registrations = db.relationship('Registration', backref='event', lazy=True)

class Registration(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    alumni_id = db.Column(db.Integer, db.ForeignKey('alumni.id'), nullable=False)
    event_id = db.Column(db.Integer, db.ForeignKey('event.id'), nullable=False)
    registered_at = db.Column(db.DateTime, default=datetime.utcnow)
    attending_with = db.Column(db.Integer, default=1)
    special_requirements = db.Column(db.Text)

@app.route('/')
def index():
    search = request.args.get('search')
    category = request.args.get('category')
    
    query = Event.query.filter(Event.event_date >= datetime.utcnow())
    
    if search:
        query = query.filter(Event.title.contains(search) | Event.description.contains(search))
    
    if category:
        query = query.filter(Event.category == category)
        
    events = query.order_by(Event.event_date).all()
    
    registered_events = []
    if session.get('alumni_id'):
        registrations = Registration.query.filter_by(alumni_id=session['alumni_id']).all()
        registered_events = [reg.event_id for reg in registrations]
    return render_template('index.html', events=events, registered_events=registered_events)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        password = request.form.get('password')
        batch_year = request.form.get('batch_year')
        phone = request.form.get('phone')
        
        if Alumni.query.filter_by(email=email).first():
            flash('Email already registered!', 'error')
            return redirect(url_for('register'))
        
        hashed_password = generate_password_hash(password)
        new_alumni = Alumni(name=name, email=email, password=hashed_password, 
                          batch_year=batch_year, phone=phone)
        db.session.add(new_alumni)
        db.session.commit()
        
        flash('Registration successful! Please login.', 'success')
        return redirect(url_for('login'))
    
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        
        alumni = Alumni.query.filter_by(email=email).first()
        
        if alumni and check_password_hash(alumni.password, password):
            session['alumni_id'] = alumni.id
            flash('Login successful!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid email or password!', 'error')
    
    return render_template('login.html')

@app.route('/dashboard')
def dashboard():
    if not session.get('alumni_id'):
        flash('Please login first!', 'error')
        return redirect(url_for('login'))
    
    alumni = Alumni.query.get(session['alumni_id'])
    return render_template('dashboard.html', alumni=alumni)

@app.route('/profile/edit', methods=['GET', 'POST'])
def edit_profile():
    if not session.get('alumni_id'):
        return redirect(url_for('login'))
    
    alumni = Alumni.query.get(session['alumni_id'])
    
    if request.method == 'POST':
        alumni.name = request.form.get('name')
        alumni.batch_year = request.form.get('batch_year')
        alumni.phone = request.form.get('phone')
        
        db.session.commit()
        flash('Profile updated successfully!', 'success')
        return redirect(url_for('dashboard'))
        
    return render_template('profile_edit.html', alumni=alumni)

@app.route('/events')
def events():
    return redirect(url_for('index'))

@app.route('/register_event/<int:event_id>', methods=['POST'])
def register_event(event_id):
    if not session.get('alumni_id'):
        flash('Please login first!', 'error')
        return redirect(url_for('login'))
    
    event = Event.query.get_or_404(event_id)
    alumni_id = session['alumni_id']
    
    existing = Registration.query.filter_by(alumni_id=alumni_id, event_id=event_id).first()
    if existing:
        flash('You are already registered for this event!', 'error')
        return redirect(url_for('index'))
    
    if event.max_attendees:
        current_count = len(event.registrations)
        if current_count >= event.max_attendees:
            flash('Sorry, this event is full!', 'error')
            return redirect(url_for('index'))
    
    new_registration = Registration(alumni_id=alumni_id, event_id=event_id)
    db.session.add(new_registration)
    db.session.commit()
    
    flash('Successfully registered for the event!', 'success')
    return redirect(url_for('dashboard'))

@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out successfully!', 'success')
    return redirect(url_for('index'))

def init_db():
    with app.app_context():
        # Clear database and recreate for the new schema
        db.drop_all() 
        db.create_all()
        
        if Event.query.count() == 0:
            sample_events = [
                Event(
                    title='Annual Alumni Reunion 2025',
                    description='Join us for our biggest reunion yet! Network, reminisce, and celebrate across multiple generations of graduates.',
                    event_date=datetime(2025, 12, 15, 18, 0),
                    venue='Grand Hall, Main Campus',
                    category='reunion',
                    max_attendees=200
                ),
                Event(
                    title='Global Career Summit',
                    description='Connect with top-tier alumni from tech, finance, and healthcare industries. Mock interviews and resume reviews included.',
                    event_date=datetime(2025, 11, 20, 17, 0),
                    venue='Virtual / Conference Center',
                    category='career',
                    max_attendees=500
                ),
                Event(
                    title='Alumni Cricket Match',
                    description='Dust off your kits! The annual inter-batch cricket tournament is back. Family food festival included.',
                    event_date=datetime(2025, 11, 30, 10, 0),
                    venue='University Sports Complex',
                    category='sports',
                    max_attendees=150
                ),
                Event(
                    title='AI & Future of Work Seminar',
                    description='A deep dive into how AI is shaping industries, led by our distinguished alumni experts.',
                    event_date=datetime(2025, 12, 5, 14, 0),
                    venue='Engineering Auditorium',
                    category='seminar',
                    max_attendees=100
                )
            ]
            
            for event in sample_events:
                db.session.add(event)
            
            db.session.commit()

if __name__ == '__main__':
    init_db()
    app.run(debug=True, port=5000)
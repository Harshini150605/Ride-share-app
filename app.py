from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import (
    LoginManager, UserMixin, login_user,
    login_required, logout_user, current_user
)
from werkzeug.security import generate_password_hash, check_password_hash
import requests
import smtplib
from email.mime.text import MIMEText

app = Flask(__name__)
app.secret_key = 'a8f9b$@X#kL2^!s1&9qZ#7tB'

# Database setup
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///users.db'
db = SQLAlchemy(app)

login_manager = LoginManager()
login_manager.login_view = 'login'
login_manager.init_app(app)

# ---------------------- Models ----------------------
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    institution = db.Column(db.String(100), nullable=True)

class Ride(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    from_location = db.Column(db.String(100), nullable=False)
    to_location = db.Column(db.String(100), nullable=False)
    date = db.Column(db.String(20), nullable=False)
    time = db.Column(db.String(10), nullable=False)
    seats = db.Column(db.Integer, nullable=False)
    user = db.relationship('User', backref='rides')

class Booking(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    ride_id = db.Column(db.Integer, db.ForeignKey('ride.id'), nullable=False)
    user = db.relationship('User', backref='bookings')
    ride = db.relationship('Ride', backref='bookings')

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# ---------------------- Email Function ----------------------
def send_email(to, subject, message):
    sender = 'harshinijangam@gmail.com'  # ✅ Your Gmail
    password = 'percdcaxatoquabh'        # ✅ Your Gmail App Password

    msg = MIMEText(message)
    msg['Subject'] = subject
    msg['From'] = sender
    msg['To'] = to

    with smtplib.SMTP_SSL('smtp.gmail.com', 465) as server:
        server.login(sender, password)
        server.send_message(msg)

# ---------------------- Routes ----------------------
@app.route('/')
def home():
    return render_template('home.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        recaptcha_response = request.form['g-recaptcha-response']
        payload = {
            'secret': '6LdOv2crAAAAAOU4qSL5n3JWq44wQL_LsFGrXJvl',
            'response': recaptcha_response
        }
        result = requests.post('https://www.google.com/recaptcha/api/siteverify', data=payload).json()
        if not result.get('success'):
            flash('reCAPTCHA verification failed.', 'danger')
            return redirect(url_for('signup'))

        email = request.form['email']
        password = request.form['password']
        institution = request.form['institution']
        hashed_password = generate_password_hash(password, method='pbkdf2:sha256')

        if User.query.filter_by(email=email).first():
            flash('Email already registered.', 'warning')
            return redirect(url_for('login'))

        new_user = User(email=email, password=hashed_password, institution=institution)
        db.session.add(new_user)
        db.session.commit()

        flash('Account created successfully.', 'success')
        return redirect(url_for('login'))

    return render_template('signup.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password, password):
            login_user(user)
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid credentials.', 'danger')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('home'))

@app.route('/dashboard')
@login_required
def dashboard():
    rides = Ride.query.filter_by(user_id=current_user.id).all()
    bookings = Booking.query.filter_by(user_id=current_user.id).all()
    return render_template('dashboard.html', user=current_user, rides=rides, bookings=bookings)

@app.route('/offer', methods=['GET', 'POST'])
@login_required
def offer_ride():
    if request.method == 'POST':
        ride = Ride(
            user_id=current_user.id,
            from_location=request.form['from_location'],
            to_location=request.form['to_location'],
            date=request.form['date'],
            time=request.form['time'],
            seats=int(request.form['seats'])
        )
        db.session.add(ride)
        db.session.commit()
        flash('Ride offered successfully.', 'success')
        return redirect(url_for('dashboard'))
    return render_template('offer_ride.html')

@app.route('/request', methods=['GET', 'POST'])
@login_required
def request_ride():
    if request.method == 'POST':
        matched_rides = Ride.query.filter_by(
            from_location=request.form['from_location'],
            to_location=request.form['to_location'],
            date=request.form['date'],
            time=request.form['time']
        ).filter(Ride.seats > 0).all()
        return render_template('ride_matches.html', rides=matched_rides)
    return render_template('request_ride.html')

@app.route('/book/<int:ride_id>', methods=['POST'])
@login_required
def book_ride(ride_id):
    ride = Ride.query.get_or_404(ride_id)
    if ride.user_id == current_user.id:
        flash("You cannot book your own ride.", "danger")
        return redirect(url_for('dashboard'))

    if ride.seats > 0:
        ride.seats -= 1
        booking = Booking(user_id=current_user.id, ride_id=ride.id)
        db.session.add(booking)
        db.session.commit()

        # Send email to user
        send_email(current_user.email, "Ride Booked", f"✅ Your ride from {ride.from_location} to {ride.to_location} on {ride.date} at {ride.time} is booked.\nIt will arrive in 5-10 minutes.")

        # Send email to ride provider
        send_email(ride.user.email, "Ride Booked", f"📢 Your ride from {ride.from_location} to {ride.to_location} has been booked by {current_user.email}.")

        flash("Ride booked and email notifications sent!", "success")
    else:
        flash("No seats available.", "danger")
    return redirect(url_for('dashboard'))

@app.route('/cancel/<int:booking_id>', methods=['POST'])
@login_required
def cancel_booking(booking_id):
    booking = Booking.query.get_or_404(booking_id)
    if booking.user_id != current_user.id:
        flash("You are not authorized to cancel this booking.", "danger")
        return redirect(url_for('dashboard'))

    booking.ride.seats += 1
    db.session.delete(booking)
    db.session.commit()
    flash("Booking cancelled successfully.", "info")
    return redirect(url_for('dashboard'))

# ---------------------- Run App ----------------------
if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)







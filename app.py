from flask import Flask, render_template, request, redirect, session, url_for, flash
from flask_bcrypt import Bcrypt
import sqlite3
import pyotp
import qrcode
import io
import base64
import time

app = Flask(__name__)
app.secret_key = 'your_super_secret_key_here' # Needed for session management
bcrypt = Bcrypt(app)

# Helper function to connect to the database
def get_db_connection():
    conn = sqlite3.connect('database.db')
    conn.row_factory = sqlite3.Row # This lets us access columns by name
    return conn
# select for regis
@app.route('/')
def home():
    # Automatically redirect visitors to the login page
    return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        # 1. Hash the password using bcrypt
        hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')

        # 2. Generate a random TOTP secret for Google Authenticator
        totp_secret = pyotp.random_base32()

        # 3. Save the new user to the database
        conn = get_db_connection()
        try:
            conn.execute('INSERT INTO users (username, password, totp_secret) VALUES (?, ?, ?)',
                         (username, hashed_password, totp_secret))
            conn.commit()
        except sqlite3.IntegrityError:
            conn.close()
            return "Username already exists!"
        conn.close()

        # 4. Generate QR Code
        # We create a URI that Google Authenticator understands
        totp_uri = pyotp.totp.TOTP(totp_secret).provisioning_uri(name=username, issuer_name="SecureLoginLab")
        qr = qrcode.make(totp_uri)

        # Convert the QR code image into text (base64) so we can pass it directly to the HTML page
        buf = io.BytesIO()
        qr.save(buf)
        qr_base64 = base64.b64encode(buf.getvalue()).decode('utf-8')

        return render_template('register_success.html', qr_code=qr_base64)

    # If it's a GET request, just show the registration form
    return render_template('register.html')

# === PASTE THESE RIGHT BELOW YOUR LOGIN ROUTE ===

@app.route('/otp', methods=['GET', 'POST'])
def otp():
    if request.method == 'POST':
        user_otp = request.form['otp']
        secret = session.get('totp_secret')

        if not secret:
            return "Session expired. Login again."

        totp = pyotp.TOTP(secret)

        # Verify the OTP. We allow a small time window (valid_window=1) to account for slight clock delays
        if totp.verify(user_otp, valid_window=1):
            return redirect(url_for('dashboard'))
        else:
            return "Invalid OTP"

    # If it's a GET request, show the OTP entry form
    return render_template('otp.html')


@app.route('/dashboard')
def dashboard():
    # Make sure the user actually logged in by checking the session
    if 'username' in session:
        return render_template('dashboard.html', username=session['username'])
    else:
        return redirect(url_for('login'))

# ================================================

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()

        if user:
            # 1. Check if the account is currently locked out
            if user['locked_until'] > time.time():
                conn.close()
                return "Account locked. Try again later."

            # 2. Verify the hashed password
            if bcrypt.check_password_hash(user['password'], password):
                # Success! Reset failed attempts to 0
                conn.execute('UPDATE users SET failed_attempts = 0, locked_until = 0 WHERE username = ?', (username,))
                conn.commit()
                conn.close()

                # Save user info in the session so the OTP page knows who is logging in
                session['username'] = username
                session['totp_secret'] = user['totp_secret']
                return redirect(url_for('otp'))
            else:
                # Failure! Increment the failed attempts counter
                attempts = user['failed_attempts'] + 1
                if attempts >= 5:
                    # Lock out for 60 seconds
                    lock_time = time.time() + 60
                    conn.execute('UPDATE users SET failed_attempts = ?, locked_until = ? WHERE username = ?', 
                                 (attempts, lock_time, username))
                else:
                    conn.execute('UPDATE users SET failed_attempts = ? WHERE username = ?', (attempts, username))
                
                conn.commit()
                conn.close()
                return "Invalid credentials"
        else:
            conn.close()
            return "Invalid credentials"

    # If it's a GET request, show the login form
    return render_template('login.html')

# ===================================

# This block should always stay at the very bottom!
if __name__ == '__main__':
    app.run(debug=True)
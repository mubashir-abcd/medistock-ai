"""
Authentication Routes and Decorators for MediStock
Session-based authentication with Werkzeug password hashing
"""

from functools import wraps
from flask import Blueprint, render_template, request, redirect, url_for, session, flash, g
from werkzeug.security import check_password_hash, generate_password_hash
from db import query_db, execute_db

auth_bp = Blueprint('auth', __name__)

def login_required(f):
    """
    Decorator to protect routes from unauthenticated access.
    Redirects unauthenticated users to the login page.
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('auth.login', next=request.path))
        return f(*args, **kwargs)
    return decorated_function

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    # If already logged in, redirect directly to dashboard
    if 'user_id' in session:
        return redirect(url_for('dashboard.index'))
        
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()
        
        if not username or not password:
            flash('Both username and password are required.', 'danger')
            return render_template('login.html', username=username)
            
        try:
            # Query user from MySQL database
            user = query_db("SELECT * FROM users WHERE username = %s", (username,), one=True)
            
            if user and check_password_hash(user['password_hash'], password):
                # Establish session
                session.clear()
                session['user_id'] = user['id']
                session['username'] = user['username']
                session['full_name'] = user['full_name']
                session['role'] = user['role']
                
                flash(f'Welcome back, {user["full_name"]}!', 'success')
                next_page = request.args.get('next')
                if next_page and next_page.startswith('/'):
                    return redirect(next_page)
                return redirect(url_for('dashboard.index'))
            else:
                flash('Invalid username or password. Please try again.', 'danger')
        except Exception as e:
            flash(f'Database connection error: {str(e)}. Please ensure MySQL is running.', 'danger')
            
    return render_template('login.html')

@auth_bp.route('/logout')
def logout():
    """Clear session and log the user out."""
    session.clear()
    flash('You have been logged out successfully.', 'info')
    return redirect(url_for('auth.login'))


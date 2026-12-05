# Simple email/password authentication for SFT Platform
import os
import hashlib
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from flask_login import login_user, logout_user, login_required
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, User, UserActivity
from datetime import datetime
import json

simple_auth_bp = Blueprint('simple_auth', __name__)

def hash_password(password):
    """Hash password with salt"""
    salt = os.urandom(32)
    key = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, 100000)
    return salt + key

def verify_password(stored_password, provided_password):
    """Verify password against stored hash"""
    try:
        salt = stored_password[:32]
        stored_key = stored_password[32:]
        new_key = hashlib.pbkdf2_hmac('sha256', provided_password.encode('utf-8'), salt, 100000)
        return stored_key == new_key
    except:
        return False

@simple_auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    """Simple email/password login"""
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        
        if not email or not password:
            flash('Please enter both email and password', 'error')
            return render_template('simple_login.html')
        
        # Find user by email
        user = User.query.filter_by(email=email).first()
        
        if user and user.password_hash and verify_password(user.password_hash, password):
            # Login successful
            login_user(user)
            
            # Log activity
            activity = UserActivity(
                user_id=user.id,
                activity_type="user_login",
                details=json.dumps({"action": "User logged in with email/password", "email": email})
            )
            db.session.add(activity)
            db.session.commit()
            
            # Redirect to dashboard
            next_url = request.args.get('next') or url_for('dashboard')
            return redirect(next_url)
        else:
            flash('Invalid email or password', 'error')
    
    return render_template('simple_login.html')

@simple_auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    """Simple email/password registration"""
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        first_name = request.form.get('first_name', '').strip()
        last_name = request.form.get('last_name', '').strip()
        
        # Validation
        if not email or not password:
            flash('Email and password are required', 'error')
            return render_template('simple_register.html')
        
        if password != confirm_password:
            flash('Passwords do not match', 'error')
            return render_template('simple_register.html')
        
        if len(password) < 6:
            flash('Password must be at least 6 characters', 'error')
            return render_template('simple_register.html')
        
        # Check if user exists
        existing_user = User.query.filter_by(email=email).first()
        if existing_user:
            flash('Email already registered', 'error')
            return render_template('simple_register.html')
        
        # Create new user
        try:
            user = User(
                id=f"email_{hash(email)}_{User.query.count() + 1}",
                email=email,
                first_name=first_name,
                last_name=last_name,
                auth_provider='email',
                password_hash=hash_password(password)
            )
            
            db.session.add(user)
            
            # Log registration activity
            activity = UserActivity(
                user_id=user.id,
                activity_type="user_registered",
                details=json.dumps({"action": "User registered with email/password", "email": email})
            )
            db.session.add(activity)
            
            db.session.commit()
            
            # Auto-login after registration
            login_user(user)
            flash('Registration successful! Welcome to SFT Platform', 'success')
            return redirect(url_for('dashboard'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Registration failed: {str(e)}', 'error')
    
    return render_template('simple_register.html')

@simple_auth_bp.route('/logout')
@login_required
def logout():
    """Logout user"""
    logout_user()
    flash('You have been logged out', 'info')
    return redirect(url_for('index'))
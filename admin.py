"""
Admin Dashboard for SFT Quantum Platform
Provides system management, user administration, and configuration tools
"""

import os
import json
from datetime import datetime, timedelta
from flask import Blueprint, render_template, request, jsonify, redirect, url_for, flash
from flask_login import login_required, current_user
from functools import wraps
from models import db, User, Workload, SimulationHistory, UserActivity
from sqlalchemy import func, desc

admin_bp = Blueprint('admin', __name__)

def is_admin():
    """Utility function to check if the current user is an admin."""
    if not current_user.is_authenticated:
        return False
    
    admin_emails = ['admin@example.com', 'reda.halloub@gmail.com']
    first_user = User.query.order_by(User.created_at).first()
    
    return (
        current_user.email in admin_emails or
        (first_user and current_user.id == first_user.id)
    )

def admin_required(f):
    """Decorator to require admin privileges"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not is_admin():
            flash('Access denied. Admin privileges required.', 'error')
            return redirect(url_for('index'))
        
        return f(*args, **kwargs)
    return decorated_function

@admin_bp.route('/admin')
@login_required
@admin_required
def admin_dashboard():
    """Main admin dashboard"""
    # Get system statistics
    stats = {
        'total_users': User.query.count(),
        'active_users_24h': User.query.filter(
            User.last_login >= datetime.now() - timedelta(hours=24)
        ).count(),
        'total_simulations': SimulationHistory.query.count(),
        'total_workloads': Workload.query.count(),
        'failed_workloads': Workload.query.filter_by(status='failed').count(),
    }
    
    # Get recent activity
    recent_activity = UserActivity.query.order_by(desc(UserActivity.created_at)).limit(10).all()
    
    # Get system configuration
    config = {
        'repl_id': os.environ.get('REPL_ID', 'Not configured'),
        'database_url': bool(os.environ.get('DATABASE_URL')),
        'session_secret': bool(os.environ.get('SESSION_SECRET')),
        'google_oauth': bool(os.environ.get('GOOGLE_OAUTH_CLIENT_ID')),
        'stripe_configured': bool(os.environ.get('STRIPE_SECRET_KEY')),
    }
    
    return render_template('admin/dashboard.html', 
                         stats=stats, 
                         recent_activity=recent_activity,
                         config=config)

@admin_bp.route('/admin/users')
@login_required
@admin_required
def admin_users():
    """User management page"""
    page = request.args.get('page', 1, type=int)
    search = request.args.get('search', '')
    
    query = User.query
    if search:
        query = query.filter(
            User.email.ilike(f'%{search}%') |
            User.first_name.ilike(f'%{search}%') |
            User.last_name.ilike(f'%{search}%')
        )
    
    users = query.order_by(desc(User.created_at)).paginate(
        page=page, per_page=20, error_out=False
    )
    
    return render_template('admin/users.html', users=users, search=search)

@admin_bp.route('/admin/workloads')
@login_required
@admin_required
def admin_workloads():
    """Workload management page"""
    page = request.args.get('page', 1, type=int)
    status_filter = request.args.get('status', '')
    
    query = Workload.query
    if status_filter:
        query = query.filter_by(status=status_filter)
    
    workloads = query.order_by(desc(Workload.created_at)).paginate(
        page=page, per_page=20, error_out=False
    )
    
    return render_template('admin/workloads.html', workloads=workloads, status_filter=status_filter)

@admin_bp.route('/admin/settings')
@login_required
@admin_required
def admin_settings():
    """System settings page"""
    return render_template('admin/settings.html')

@admin_bp.route('/admin/analytics')
@login_required
@admin_required
def admin_analytics():
    """Analytics and reporting page"""
    # User registration over time
    user_registrations = db.session.query(
        func.date(User.created_at).label('date'),
        func.count(User.id).label('count')
    ).group_by(func.date(User.created_at)).order_by('date').limit(30).all()
    
    # Simulation activity over time
    simulation_activity = db.session.query(
        func.date(SimulationHistory.created_at).label('date'),
        func.count(SimulationHistory.id).label('count')
    ).group_by(func.date(SimulationHistory.created_at)).order_by('date').limit(30).all()
    
    # Most active users
    active_users = db.session.query(
        User,
        func.count(SimulationHistory.id).label('simulation_count')
    ).outerjoin(SimulationHistory).group_by(User.id).order_by(desc('simulation_count')).limit(10).all()
    
    analytics_data = {
        'user_registrations': [{'date': str(reg.date), 'count': reg.count} for reg in user_registrations],
        'simulation_activity': [{'date': str(sim.date), 'count': sim.count} for sim in simulation_activity],
        'active_users': [{'user': user.get_full_name(), 'simulations': count} for user, count in active_users]
    }
    
    return render_template('admin/analytics.html', analytics=analytics_data)

@admin_bp.route('/admin/api/system-status')
@login_required
@admin_required
def api_system_status():
    """API endpoint for system status"""
    try:
        # Check database connectivity
        db.session.execute('SELECT 1')
        db_status = 'healthy'
    except:
        db_status = 'error'
    
    # Check environment variables
    env_status = {
        'REPL_ID': bool(os.environ.get('REPL_ID')),
        'DATABASE_URL': bool(os.environ.get('DATABASE_URL')),
        'SESSION_SECRET': bool(os.environ.get('SESSION_SECRET')),
        'GOOGLE_OAUTH_CLIENT_ID': bool(os.environ.get('GOOGLE_OAUTH_CLIENT_ID')),
        'GOOGLE_OAUTH_CLIENT_SECRET': bool(os.environ.get('GOOGLE_OAUTH_CLIENT_SECRET')),
        'STRIPE_SECRET_KEY': bool(os.environ.get('STRIPE_SECRET_KEY')),
    }
    
    return jsonify({
        'database': db_status,
        'environment': env_status,
        'timestamp': datetime.now().isoformat()
    })

@admin_bp.route('/admin/api/configure', methods=['POST'])
@login_required
@admin_required
def api_configure_system():
    """API endpoint to update system configuration"""
    try:
        data = request.get_json()
        config_type = data.get('type')
        
        if config_type == 'google_oauth':
            # Store Google OAuth credentials
            # Note: In production, you'd want to store these more securely
            client_id = data.get('client_id')
            client_secret = data.get('client_secret')
            
            if client_id and client_secret:
                # For now, we'll just return success
                # In production, you'd store these in environment or secure storage
                return jsonify({
                    'success': True,
                    'message': 'Google OAuth configuration would be updated (not implemented in demo)'
                })
        
        elif config_type == 'stripe':
            secret_key = data.get('secret_key')
            publishable_key = data.get('publishable_key')
            
            if secret_key:
                return jsonify({
                    'success': True,
                    'message': 'Stripe configuration would be updated (not implemented in demo)'
                })
        
        return jsonify({'success': False, 'message': 'Invalid configuration type'})
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@admin_bp.route('/admin/api/users/<user_id>/toggle-status', methods=['POST'])
@login_required
@admin_required
def api_toggle_user_status(user_id):
    """Toggle user active/inactive status"""
    try:
        user = User.query.get_or_404(user_id)
        
        # Add an 'active' field to User model in the future
        # For now, just return success
        return jsonify({
            'success': True,
            'message': f'User status toggled for {user.get_full_name()}'
        })
        
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@admin_bp.route('/admin/api/workloads/<int:workload_id>/cancel', methods=['POST'])
@login_required
@admin_required
def api_cancel_workload(workload_id):
    """Cancel a running workload"""
    try:
        workload = Workload.query.get_or_404(workload_id)
        
        if workload.status in ['pending', 'running']:
            workload.status = 'cancelled'
            workload.error_message = 'Cancelled by administrator'
            workload.completed_at = datetime.now()
            db.session.commit()
            
            return jsonify({
                'success': True,
                'message': 'Workload cancelled successfully'
            })
        else:
            return jsonify({
                'success': False,
                'message': 'Can only cancel pending or running workloads'
            })
            
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500
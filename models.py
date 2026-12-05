from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from flask_dance.consumer.storage.sqla import OAuthConsumerMixin
from sqlalchemy import UniqueConstraint, JSON
import json

db = SQLAlchemy()

# User model for authentication and profile
class User(UserMixin, db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.String, primary_key=True)  # User ID (replit_xxx or google_xxx)
    email = db.Column(db.String, unique=True, nullable=True)
    first_name = db.Column(db.String, nullable=True)
    last_name = db.Column(db.String, nullable=True)
    profile_image_url = db.Column(db.String, nullable=True)
    auth_provider = db.Column(db.String, default='replit')  # 'replit', 'google', or 'email'
    password_hash = db.Column(db.LargeBinary, nullable=True)  # For email/password auth
    
    # User preferences and stats
    preferred_theme = db.Column(db.String, default='light')
    preferred_language = db.Column(db.String, default='en')
    total_simulations = db.Column(db.Integer, default=0)
    total_algorithms_run = db.Column(db.Integer, default=0)
    favorite_algorithms = db.Column(db.Text, default='[]')  # JSON array
    
    created_at = db.Column(db.DateTime, default=datetime.now)
    updated_at = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now)
    last_login = db.Column(db.DateTime, default=datetime.now)
    
    # Relationships
    workloads = db.relationship('Workload', backref='user', lazy=True, cascade='all, delete-orphan')
    simulations = db.relationship('SimulationHistory', backref='user', lazy=True, cascade='all, delete-orphan')

    def get_favorite_algorithms_list(self):
        try:
            return json.loads(self.favorite_algorithms) if self.favorite_algorithms else []
        except:
            return []
    
    def add_favorite_algorithm(self, algorithm_name):
        favorites = self.get_favorite_algorithms_list()
        if algorithm_name not in favorites:
            favorites.append(algorithm_name)
            self.favorite_algorithms = json.dumps(favorites)
    
    def get_full_name(self):
        if self.first_name and self.last_name:
            return f"{self.first_name} {self.last_name}"
        elif self.first_name:
            return self.first_name
        else:
            return self.email or f"User {self.id[:8]}"

# OAuth model for Replit authentication
class OAuth(OAuthConsumerMixin, db.Model):
    user_id = db.Column(db.String, db.ForeignKey(User.id))
    browser_session_key = db.Column(db.String, nullable=False)
    user = db.relationship(User)

    __table_args__ = (UniqueConstraint(
        'user_id',
        'browser_session_key', 
        'provider',
        name='uq_user_browser_session_key_provider',
    ),)

# Workload tracking for quantum computing tasks
class Workload(db.Model):
    __tablename__ = 'workloads'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.String, db.ForeignKey('users.id'), nullable=False)
    
    # Workload details
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    workload_type = db.Column(db.String(50), nullable=False)  # 'simulation', 'algorithm', 'custom_circuit'
    status = db.Column(db.String(20), default='pending')  # pending, running, completed, failed
    
    # Quantum computing specific
    num_qubits = db.Column(db.Integer)
    gates_count = db.Column(db.Integer)
    circuit_depth = db.Column(db.Integer)
    algorithm_name = db.Column(db.String(100))
    
    # Performance metrics  
    execution_time = db.Column(db.Float)  # seconds
    memory_usage = db.Column(db.Float)   # MB
    success_probability = db.Column(db.Float)
    
    # Results and configuration
    input_data = db.Column(db.Text)  # JSON string
    output_data = db.Column(db.Text) # JSON string
    error_message = db.Column(db.Text)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.now)
    started_at = db.Column(db.DateTime)
    completed_at = db.Column(db.DateTime)
    
    def get_duration(self):
        if self.started_at and self.completed_at:
            return (self.completed_at - self.started_at).total_seconds()
        return None
    
    def get_input_data_dict(self):
        try:
            return json.loads(self.input_data) if self.input_data else {}
        except:
            return {}
    
    def get_output_data_dict(self):
        try:
            return json.loads(self.output_data) if self.output_data else {}
        except:
            return {}

# Simulation history for tracking quantum simulations
class SimulationHistory(db.Model):
    __tablename__ = 'simulation_history'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.String, db.ForeignKey('users.id'), nullable=False)
    
    # Simulation details
    circuit_config = db.Column(db.Text, nullable=False)  # JSON string of gates and qubits
    num_qubits = db.Column(db.Integer, nullable=False)
    total_gates = db.Column(db.Integer)
    
    # Results
    probabilities = db.Column(db.Text)  # JSON array of probabilities
    final_state = db.Column(db.Text)    # JSON array of state vector
    measurement_counts = db.Column(db.Text)  # JSON object of measurement results
    
    # Performance
    simulation_time = db.Column(db.Float)
    memory_used = db.Column(db.Float)
    
    # Metadata
    simulation_method = db.Column(db.String(50), default='numpy')  # numpy, sft, analytical
    created_at = db.Column(db.DateTime, default=datetime.now)
    
    def get_circuit_config_dict(self):
        try:
            return json.loads(self.circuit_config) if self.circuit_config else {}
        except:
            return {}

# User session activity tracking
class UserActivity(db.Model):
    __tablename__ = 'user_activity'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.String, db.ForeignKey('users.id'), nullable=False)
    
    activity_type = db.Column(db.String(50), nullable=False)  # login, simulation, algorithm, logout
    details = db.Column(db.Text)  # JSON additional data
    ip_address = db.Column(db.String(45))
    user_agent = db.Column(db.String(500))
    
    created_at = db.Column(db.DateTime, default=datetime.now)
    
    user = db.relationship('User', backref='activities')
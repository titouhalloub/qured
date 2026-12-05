# Google OAuth authentication for SFT Quantum Platform

import json
import os
import requests
from flask import Blueprint, redirect, request, url_for, session
from flask_login import login_user
from oauthlib.oauth2 import WebApplicationClient
from models import db, User, UserActivity
from datetime import datetime

# Google OAuth configuration
GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_OAUTH_CLIENT_ID")
GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_OAUTH_CLIENT_SECRET")
GOOGLE_DISCOVERY_URL = "https://accounts.google.com/.well-known/openid-configuration"

# Redirect URL for development
DEV_REDIRECT_URL = f'https://{os.environ.get("REPLIT_DEV_DOMAIN", "localhost:5000")}/auth/google/callback'

def create_google_auth_blueprint():
    """Create Google OAuth blueprint"""
    
    if not GOOGLE_CLIENT_ID or not GOOGLE_CLIENT_SECRET:
        print("⚠️ Google OAuth credentials not found. Google login will be disabled.")
        print("To enable Google login:")
        print("1. Go to https://console.cloud.google.com/apis/credentials")
        print("2. Create OAuth 2.0 Client ID")
        print(f"3. Add {DEV_REDIRECT_URL} to Authorized redirect URIs")
        print("4. Set GOOGLE_OAUTH_CLIENT_ID and GOOGLE_OAUTH_CLIENT_SECRET environment variables")
        return None
    
    client = WebApplicationClient(GOOGLE_CLIENT_ID)
    google_bp = Blueprint("google_auth", __name__)
    
    @google_bp.route("/google")
    def google_login():
        """Initiate Google OAuth login"""
        try:
            # Get Google provider configuration
            google_provider_cfg = requests.get(GOOGLE_DISCOVERY_URL).json()
            authorization_endpoint = google_provider_cfg["authorization_endpoint"]

            # Use client to construct OAuth request
            request_uri = client.prepare_request_uri(
                authorization_endpoint,
                redirect_uri=request.base_url.replace("http://", "https://") + "/callback",
                scope=["openid", "email", "profile"],
            )
            return redirect(request_uri)
        except Exception as e:
            print(f"Error initiating Google login: {e}")
            return redirect(url_for('index'))

    @google_bp.route("/google/callback")
    def google_callback():
        """Handle Google OAuth callback"""
        try:
            # Get authorization code from Google
            code = request.args.get("code")
            if not code:
                return redirect(url_for('index'))

            # Get Google provider configuration
            google_provider_cfg = requests.get(GOOGLE_DISCOVERY_URL).json()
            token_endpoint = google_provider_cfg["token_endpoint"]

            # Prepare and send token request
            token_url, headers, body = client.prepare_token_request(
                token_endpoint,
                authorization_response=request.url.replace("http://", "https://"),
                redirect_url=request.base_url.replace("http://", "https://"),
                code=code,
            )
            
            token_response = requests.post(
                token_url,
                headers=headers,
                data=body,
                auth=(GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET),
            )

            # Parse the tokens
            client.parse_request_body_response(json.dumps(token_response.json()))

            # Get user info from Google
            userinfo_endpoint = google_provider_cfg["userinfo_endpoint"]
            uri, headers, body = client.add_token(userinfo_endpoint)
            userinfo_response = requests.get(uri, headers=headers, data=body)
            userinfo = userinfo_response.json()

            # Verify email
            if not userinfo.get("email_verified"):
                print("User email not verified by Google")
                return redirect(url_for('index'))

            # Extract user information
            users_email = userinfo["email"]
            users_name = userinfo.get("name", userinfo.get("given_name", "Google User"))
            profile_image = userinfo.get("picture")

            # Check if user exists
            user = User.query.filter_by(email=users_email).first()
            
            if not user:
                # Create new user
                user = User(
                    id=f"google_{userinfo['sub']}",  # Use Google's sub as unique ID
                    email=users_email,
                    first_name=userinfo.get("given_name"),
                    last_name=userinfo.get("family_name"),
                    profile_image_url=profile_image,
                    auth_provider="google"
                )
                db.session.add(user)
                
                # Log user registration activity
                activity = UserActivity(
                    user_id=user.id,
                    activity_type="user_registered",
                    description="User registered via Google OAuth",
                    metadata=json.dumps({
                        "provider": "google",
                        "email": users_email
                    })
                )
                db.session.add(activity)
                
                db.session.commit()
                print(f"New user registered via Google: {users_email}")
            else:
                # Update existing user info if needed
                if profile_image and not user.profile_image_url:
                    user.profile_image_url = profile_image
                    
                # Log login activity
                activity = UserActivity(
                    user_id=user.id,
                    activity_type="user_login",
                    description="User logged in via Google OAuth",
                    metadata=json.dumps({
                        "provider": "google",
                        "email": users_email
                    })
                )
                db.session.add(activity)
                db.session.commit()

            # Log the user in
            login_user(user)
            
            # Redirect to intended page or dashboard
            next_url = session.pop("next_url", None)
            if next_url:
                return redirect(next_url)
            return redirect(url_for('dashboard'))

        except Exception as e:
            print(f"Error in Google OAuth callback: {e}")
            return redirect(url_for('index'))

    return google_bp


def is_google_auth_available():
    """Check if Google OAuth is properly configured"""
    return bool(GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET)
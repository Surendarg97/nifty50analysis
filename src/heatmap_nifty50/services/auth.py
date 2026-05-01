"""
Authentication service for user management and session handling.
"""

import streamlit as st
from typing import Optional, Dict, Any
from heatmap_nifty50.database import db


class AuthService:
    @staticmethod
    def login(username: str, password: str) -> Optional[Dict[str, Any]]:
        """Authenticate user and return user info if successful"""
        user = db.authenticate_user(username, password)
        if user:
            st.session_state.user = user
            st.session_state.authenticated = True
            return user
        return None

    @staticmethod
    def logout():
        """Clear user session"""
        if 'user' in st.session_state:
            del st.session_state.user
        if 'authenticated' in st.session_state:
            del st.session_state.authenticated

    @staticmethod
    def is_authenticated() -> bool:
        """Check if user is currently authenticated"""
        return st.session_state.get('authenticated', False)

    @staticmethod
    def get_current_user() -> Optional[Dict[str, Any]]:
        """Get current authenticated user info"""
        return st.session_state.get('user')

    @staticmethod
    def require_auth():
        """Require authentication, redirect to login if not authenticated"""
        if not AuthService.is_authenticated():
            st.error("Please log in to access this page.")
            st.stop()

    @staticmethod
    def register_user(username: str, password: str, first_name: str, last_name: str, email: str = None) -> tuple[bool, str]:
        """Register a new user"""
        if len(password) < 6:
            return False, "Password must be at least 6 characters long."

        if not username or not first_name or not last_name:
            return False, "Username, first name, and last name are required."

        success = db.create_user(username, password, first_name, last_name, email)
        if success:
            return True, "User registered successfully!"
        else:
            return False, "Username already exists. Please choose a different username."

    @staticmethod
    def reset_password(username: str, new_password: str) -> tuple[bool, str]:
        """Reset user password"""
        if len(new_password) < 6:
            return False, "Password must be at least 6 characters long."

        user = db.get_user_by_username(username)
        if not user:
            return False, "User not found."

        success = db.update_user_password(username, new_password)
        if success:
            return True, "Password reset successfully!"
        else:
            return False, "Failed to reset password."


# Initialize auth service
auth_service = AuthService()
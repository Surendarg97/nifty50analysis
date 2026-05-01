"""
Login and registration UI for the NIFTY 50 Heatmap application.
"""

import streamlit as st
from heatmap_nifty50.services.auth import auth_service


def _hide_sidebar_for_login() -> None:
    st.markdown(
        """
        <style>
        section[data-testid="stSidebar"] {
            visibility: hidden !important;
            width: 0px !important;
            margin: 0 !important;
            padding: 0 !important;
        }
        div[data-testid="stVerticalBlock"] {
            padding-left: 0 !important;
        }
        """,
        unsafe_allow_html=True,
    )


def show_login_page() -> None:
    """Display the login page"""
    _hide_sidebar_for_login()
    st.title("🔐 Login to NIFTY 50 Heatmap")

    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        st.markdown("---")
        with st.form("login_form"):
            username = st.text_input("Username", placeholder="Enter your username")
            password = st.text_input("Password", type="password", placeholder="Enter your password")
            col1, col2, col3 = st.columns([1, 1, 1])
            with col2:
                login_button = st.form_submit_button("Login", use_container_width=True)

        if login_button:
            if not username or not password:
                st.error("Please enter both username and password.")
            else:
                with st.spinner("Authenticating..."):
                    user = auth_service.login(username, password)
                    if user:
                        st.success(f"Welcome back, {user['first_name']}!")
                        st.session_state.page = "dashboard"
                        st.rerun()
                    else:
                        st.error("Invalid username or password.")

        st.markdown("---")
        col1, col2 = st.columns(2)
        with col1:
            if st.button("Create New Account", use_container_width=True):
                st.session_state.page = "register"
                st.rerun()
        with col2:
            if st.button("Forgot Password?", use_container_width=True):
                st.session_state.page = "forgot_password"
                st.rerun()

        with st.expander("Demo Credentials"):
            st.info(
                """
                **For testing purposes, you can create a new account or use these demo credentials:**

                - Username: `demo`
                - Password: `demo123`

                *Note: Create your own account for production use.*
                """
            )


def show_register_page() -> None:
    """Display the user registration page"""
    _hide_sidebar_for_login()
    st.title("📝 Create New Account")

    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        st.markdown("---")
        with st.form("register_form"):
            col1, col2 = st.columns(2)
            with col1:
                first_name = st.text_input("First Name", placeholder="Enter your first name")
            with col2:
                last_name = st.text_input("Last Name", placeholder="Enter your last name")

            username = st.text_input("Username", placeholder="Choose a username")
            email = st.text_input("Email (Optional)", placeholder="Enter your email")

            col1, col2 = st.columns(2)
            with col1:
                password = st.text_input("Password", type="password", placeholder="Create a password")
            with col2:
                confirm_password = st.text_input("Confirm Password", type="password", placeholder="Confirm your password")

            register_button = st.form_submit_button("Create Account", use_container_width=True)

        if register_button:
            if not first_name or not last_name or not username or not password:
                st.error("Please fill in all required fields.")
            elif password != confirm_password:
                st.error("Passwords do not match.")
            elif len(password) < 6:
                st.error("Password must be at least 6 characters long.")
            else:
                with st.spinner("Creating account..."):
                    success, message = auth_service.register_user(username, password, first_name, last_name, email)
                    if success:
                        st.success(message)
                        st.info("You can now log in with your credentials.")
                        if st.button("Go to Login"):
                            st.session_state.page = "login"
                            st.rerun()
                    else:
                        st.error(message)

        st.markdown("---")
        if st.button("← Back to Login", use_container_width=True):
            st.session_state.page = "login"
            st.rerun()


def show_forgot_password_page() -> None:
    """Display the forgot password page"""
    _hide_sidebar_for_login()
    st.title("🔑 Reset Password")

    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        st.markdown("---")
        with st.form("forgot_password_form"):
            username = st.text_input("Username", placeholder="Enter your username")
            new_password = st.text_input("New Password", type="password", placeholder="Enter new password")
            confirm_password = st.text_input("Confirm New Password", type="password", placeholder="Confirm new password")

            reset_button = st.form_submit_button("Reset Password", use_container_width=True)

        if reset_button:
            if not username or not new_password:
                st.error("Please enter username and new password.")
            elif new_password != confirm_password:
                st.error("Passwords do not match.")
            elif len(new_password) < 6:
                st.error("Password must be at least 6 characters long.")
            else:
                with st.spinner("Resetting password..."):
                    success, message = auth_service.reset_password(username, new_password)
                    if success:
                        st.success(message)
                        st.info("You can now log in with your new password.")
                        if st.button("Go to Login"):
                            st.session_state.page = "login"
                            st.rerun()
                    else:
                        st.error(message)

        st.markdown("---")
        if st.button("← Back to Login", use_container_width=True):
            st.session_state.page = "login"
            st.rerun()


def main() -> None:
    st.set_page_config(
        page_title="Login - NIFTY 50 Heatmap",
        page_icon="🔐",
        layout="wide",
        initial_sidebar_state="collapsed",
    )

    if 'page' not in st.session_state:
        st.session_state.page = 'login'

    # Handle logout query parameter
    if st.query_params.get("logout"):
        auth_service.logout()
        st.query_params.clear()
        st.session_state.page = "login"
        st.rerun()

    if auth_service.is_authenticated():
        st.success("You are already logged in!")
        if st.button("Continue to Dashboard"):
            st.session_state.page = "dashboard"
            st.rerun()
        if st.button("Logout"):
            auth_service.logout()
            st.session_state.page = "login"
            st.rerun()
        return

    if st.session_state.page == 'login':
        show_login_page()
    elif st.session_state.page == 'register':
        show_register_page()
    elif st.session_state.page == 'forgot_password':
        show_forgot_password_page()

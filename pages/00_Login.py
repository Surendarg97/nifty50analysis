from pathlib import Path
import sys

BASE_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = BASE_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from pathlib import Path
import sys

BASE_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = BASE_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from heatmap_nifty50.ui.login_page import main

main()
    """Display the forgot password page"""
    st.title("🔑 Reset Password")

    # Center the form
    col1, col2, col3 = st.columns([1, 2, 1])

    with col2:
        st.markdown("---")

        # Password reset form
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


# Main page logic
def main():
    st.set_page_config(
        page_title="Login - NIFTY 50 Heatmap",
        page_icon="🔐",
        layout="wide",
        initial_sidebar_state="collapsed",
    )

    # Initialize session state
    if 'page' not in st.session_state:
        st.session_state.page = 'login'

    # Check if user is already authenticated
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

    # Route to appropriate page
    if st.session_state.page == 'login':
        show_login_page()
    elif st.session_state.page == 'register':
        show_register_page()
    elif st.session_state.page == 'forgot_password':
        show_forgot_password_page()


if __name__ == "__main__":
    main()
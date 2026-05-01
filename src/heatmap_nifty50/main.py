import streamlit as st
from heatmap_nifty50.services.auth import auth_service
from heatmap_nifty50.ui.contribution_dashboard import render_contribution_dashboard
from heatmap_nifty50.ui.home_dashboard import render_home_dashboard
from heatmap_nifty50.ui.login_page import main as login_main


def _hide_page_menu() -> None:
    st.markdown(
        """
        <style>
        ul[data-testid="stSidebarNavItems"] {
            display: none !important;
            visibility: hidden !important;
            height: 0 !important;
            margin: 0 !important;
            padding: 0 !important;
        }
        div[data-testid="stSidebarNav"] {
            display: none !important;
            visibility: hidden !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_app() -> None:
    """Main application entry point with authentication routing"""

    _hide_page_menu()

    if 'page' not in st.session_state:
        st.session_state.page = 'login'

    if not auth_service.is_authenticated():
        if st.session_state.page in ['login', 'register', 'forgot_password']:
            login_main()
        else:
            st.session_state.page = 'login'
            st.rerun()
    else:
        if st.session_state.page == 'dashboard':
            render_home_dashboard()
        elif st.session_state.page == 'contribution':
            render_contribution_dashboard()
        else:
            st.session_state.page = 'dashboard'
            render_home_dashboard()

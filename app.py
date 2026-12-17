"""PMA – Project Management Assistant : point d'entrée Streamlit."""
import streamlit as st
from components.chat import render_chat
from components.login import render_login
from components.projects import render_projects
from components.navigation import render_navigation, render_profile
from components.risk_manager import render_risk_manager
from components.analytics import render_analytics
from services import auth, sessions

st.set_page_config(page_title="PMA",page_icon="🤖",layout="wide",initial_sidebar_state="expanded")
sessions.flush_logout_cookie()
if st.session_state.get("auth_logged_out"):
    is_authenticated=False
else:
    try:
        is_authenticated=sessions.restore()
    except auth.AuthError as exc:
        st.error(str(exc),icon=":material/lock:")
        st.info("Consulte README.md pour configurer Supabase et les secrets Streamlit.")
        st.stop()
if not is_authenticated:
    render_login()
else:
    user=sessions.current_user()
    page=render_navigation()
    if page=="Chat":
        render_chat()
    else:
        with st.sidebar:
            render_profile(user)
        client=sessions.current_client()
        if page=="Projets":
            render_projects(client,user)
        elif page=="Risk Manager":
            render_risk_manager(client,user)
        elif page=="Analytics & KPI":
            render_analytics(client,user)


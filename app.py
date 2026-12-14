"""PMA – Project Management Assistant : point d'entrée Streamlit."""
import streamlit as st
from components.chat import render_chat
from components.login import render_login
from components.projects import render_projects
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
    page=st.sidebar.radio("Espace",["Chat","Projets"],key="workspace_page")
    if page=="Chat":
        render_chat()
    else:
        with st.sidebar:
            st.markdown(f"Connecté : {user['email']}")
            st.button("Se déconnecter",key="logout_projects",icon=":material/logout:",
                      on_click=sessions.clear,width="stretch")
        render_projects(sessions.current_client(),user)


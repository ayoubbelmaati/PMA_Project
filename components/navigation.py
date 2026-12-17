"""Navigation et profil utilisateur partagés dans la sidebar."""
import html
import streamlit as st

from components.styles import logo
from services import sessions


PAGES = (
    ("Chat", "AI Copilot Chat", ":material/chat:"),
    ("Projets", "Gestion de votre projet", ":material/folder_open:"),
    ("Risk Manager", "Risk Manager", ":material/shield:"),
    ("Analytics & KPI", "Analytics & KPI", ":material/query_stats:"),
)


def _select_page(page):
    st.session_state["workspace_page"] = page


def render_navigation():
    st.session_state.setdefault("workspace_page", "Chat")
    with st.sidebar:
        with st.container(key="sidebar-brand"):
            st.markdown(
                f'<div class="pma-brand">{logo(32)}<span class="pma-display">PMA</span></div>',
                unsafe_allow_html=True,
            )
        st.markdown('<div class="pma-nav-label">Espace de travail</div>', unsafe_allow_html=True)
        for page, label, icon in PAGES:
            st.button(
                label,
                key=f"nav_{page.lower().replace(' ', '_').replace('&', 'and')}",
                icon=icon,
                type="primary" if st.session_state["workspace_page"] == page else "secondary",
                width="stretch",
                on_click=_select_page,
                args=(page,),
            )
    return st.session_state["workspace_page"]


def render_profile(user):
    email = user["email"] if isinstance(user, dict) else str(user)
    first = email[:1].upper() if email else "?"
    safe_email = html.escape(email)
    with st.container(key="sidebar-profile"):
        st.markdown(
            f'<div class="pma-acct"><span class="pma-avatar">{html.escape(first)}</span>'
            f'<span class="pma-mail" title="{safe_email}">{safe_email}</span></div>',
            unsafe_allow_html=True,
        )
        st.button(
            "Se déconnecter", key="logout", icon=":material/logout:",
            on_click=sessions.clear, width="stretch",
        )

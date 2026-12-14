"""PMA – Project Management Assistant : point d'entrée Streamlit."""
import streamlit as st

from components.chat import render_chat
from components.login import render_login
from database import core

st.set_page_config(page_title="PMA", page_icon="🤖", layout="wide",
                   initial_sidebar_state="expanded")


@st.cache_resource
def _init_db():
    core.init()  # crée les tables au premier lancement
    return True


_init_db()

# Routage : pas connecté -> authentification, connecté -> chat
if "user" not in st.session_state:
    render_login()
else:
    render_chat()
"""Page d'accès (version sans authentification) : un clic pour entrer."""
import streamlit as st

from components.styles import inject_css, logo

DEMO_USER = "demo@pma.local"   # utilisateur fixe (sert de clé pour l'historique)
DEMO_NAME = "Demo"             # prénom affiché dans « Bonjour … »

# (nom, début %, fin %, couleur)
_ROWS = [
    ("Planification", 0, 46, "#2DD4B0"),
    ("Risques", 16, 64, "#F5B942"),
    ("Réunions", 38, 82, "#D9B8F5"),
    ("Reporting", 56, 100, "#F3E8FA"),
]


# ---------- Panneau gauche ----------
def _gantt() -> str:
    rows = ""
    for i, (name, start, end, color) in enumerate(_ROWS):
        rows += (f'<div class="g-row"><span>{name}</span><div class="g-track">'
                 f'<i class="g-bar" style="left:{start}%;width:{end - start}%;'
                 f'background:{color};animation-delay:{0.15 + i * 0.12:.2f}s"></i></div></div>')
    rows += ('<div class="g-row"><span>Livraison</span><div class="g-track">'
             '<b class="g-ms" style="left:96%"></b></div></div>')
    weeks = "".join(f"<span>S{i}</span>" for i in range(1, 7))
    return (f'<div class="gantt"><div class="g-weeks"><span></span><div>{weeks}</div></div>'
            f'{rows}</div>')


def _hero() -> str:
    return ('<div class="pma-hero">'
            '<div class="pma-hero-top">Project Management Assistant</div>'
            '<div><div class="pma-title">Des réponses de gestion de projet, appuyées sur ton cours.</div>'
            '<p class="pma-hero-p">PMA s’appuie sur Open PM² et les supports de l’ECE, '
            'et indique d’où vient chaque réponse.</p></div>'
            f'{_gantt()}</div>')


def _title(title: str, subtitle: str):
    st.markdown(f'<div class="pma-title pma-form-title">{title}</div>'
                f'<p class="pma-form-sub">{subtitle}</p>', unsafe_allow_html=True)


# ---------- Connexion en un clic ----------
def _enter():
    """Pas de vérification : on ouvre directement une session."""
    st.session_state.update(user=DEMO_USER, user_name=DEMO_NAME, conv_id=None)


def _view_login():
    _title("Connexion", "Clique sur le bouton pour accéder à PMA.")
    st.button("Se connecter", key="enter", type="primary",
              on_click=_enter, use_container_width=True)


# ---------- Page ----------
def render_login():
    inject_css("login")
    left, right = st.columns([1.15, 1], gap="large")

    with left:
        st.markdown(_hero(), unsafe_allow_html=True)

    with right:
        with st.container(key="loginbox"):
            st.markdown(f'<div class="pma-form-logo">{logo(56)}</div>', unsafe_allow_html=True)
            _view_login()
            st.markdown('<p class="pma-foot">Version de démonstration.</p>',
                        unsafe_allow_html=True)
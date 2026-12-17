"""Inscription ECE, confirmation OTP et connexion Supabase."""
import html
from pathlib import Path
import streamlit as st
from components.styles import inject_css, logo
from services import auth, sessions

_ROWS = [("Planification",0,46,"#2DD4B0"),("Risques",16,64,"#F5B942"),("Réunions",38,82,"#D9B8F5"),("Reporting",56,100,"#F3E8FA")]
def _gantt():
    rows = ""
    for i,(name,start,end,color) in enumerate(_ROWS):
        rows += f'<div class="g-row"><span>{name}</span><div class="g-track"><i class="g-bar" style="left:{start}%;width:{end-start}%;background:{color};animation-delay:{0.15+i*0.12:.2f}s"></i></div></div>'
    rows += '<div class="g-row"><span>Livraison</span><div class="g-track"><b class="g-ms" style="left:96%"></b></div></div>'
    weeks = "".join(f"<span>S{i}</span>" for i in range(1,7))
    return f'<div class="gantt"><div class="g-weeks"><span></span><div>{weeks}</div></div>{rows}</div>'
def _hero():
    return ('<div class="pma-hero"><div class="pma-hero-top">Project Management Assistant</div>'
      '<div><div class="pma-title">Des réponses de gestion de projet, appuyées sur ton cours.</div>'
      '<p class="pma-hero-p">PMA s’appuie sur Open PM² et les supports de l’ECE, et indique d’où vient chaque réponse.</p></div>'
      + _gantt() + '</div>')
def _signup():
    email=st.session_state.get("signup_email_input","")
    password=st.session_state.get("signup_password_input","")
    st.session_state.pop("signup_password_input",None)
    try:
        auth.signup(email,password)
        st.session_state["signup_email"]=auth.normalize_email(email)
    except auth.AuthError as exc:
        st.session_state["auth_error"]=str(exc)

def _verify():
    try:
        response=auth.confirm_signup(st.session_state.get("signup_email",""),st.session_state.get("signup_otp",""))
        st.session_state.pop("signup_otp",None)
        if not response.session or not response.user:
            st.session_state["auth_error"]="Compte confirmé. Connecte-toi avec ton email et ton mot de passe."
            st.session_state.pop("signup_email",None)
            return
        client=auth.create_client()
        client.auth.set_session(response.session.access_token,response.session.refresh_token)
        sessions.establish(client,response.user)
        st.session_state.pop("signup_email",None)
    except auth.AuthError as exc:
        st.session_state.pop("signup_otp",None)
        st.session_state["auth_error"]=str(exc)

def _login():
    password=st.session_state.get("login_password","")
    st.session_state.pop("login_password",None)
    try:
        response=auth.login(st.session_state.get("login_email",""),password)
        client=auth.create_client()
        client.auth.set_session(response.session.access_token,response.session.refresh_token)
        sessions.establish(client,response.user)
    except auth.AuthError as exc:
        st.session_state["auth_error"]=str(exc)

def render_login():
    inject_css("login")
    error=st.session_state.pop("auth_error",None)
    if error: st.error(error)
    left,right=st.columns([1.08,.92],gap="large",vertical_alignment="center")
    with left: st.markdown(_hero(),unsafe_allow_html=True)
    with right:
        with st.container(key="loginbox"):
            st.image(str(Path(__file__).resolve().parent.parent / "assets" / "ece-logo.svg"), width=190)
            st.markdown(f'<div class="pma-form-logo">{logo(56)}</div>',unsafe_allow_html=True)
            if st.session_state.get("signup_email"):
                email=html.escape(st.session_state["signup_email"])
                st.markdown(f'<div class="pma-title pma-form-title">Confirme ton email</div><p class="pma-form-sub">Code envoyé à {email}</p>',unsafe_allow_html=True)
                with st.form("otp_form"):
                    st.text_input("Code à 8 chiffres",key="signup_otp",max_chars=8)
                    st.form_submit_button("Confirmer",type="primary",on_click=_verify,width="stretch")
                if st.button("Renvoyer le code",key="resend_otp"):
                    try:
                        auth.resend_signup_code(st.session_state["signup_email"])
                        st.success("Un nouveau code a été envoyé.")
                    except auth.AuthError as exc: st.error(str(exc))
            else:
                login_tab,signup_tab=st.tabs(["Connexion","Créer un compte"])
                with login_tab:
                    with st.form("login_form"):
                        st.text_input("Email ECE",key="login_email")
                        st.text_input("Mot de passe",type="password",key="login_password")
                        st.form_submit_button("Se connecter",type="primary",on_click=_login,width="stretch")
                with signup_tab:
                    with st.form("signup_form"):
                        st.text_input("Email ECE",key="signup_email_input")
                        st.text_input("Mot de passe (8 caractères minimum)",type="password",key="signup_password_input")
                        st.form_submit_button("Créer mon compte",type="primary",on_click=_signup,width="stretch")
            st.markdown('<p class="pma-foot">Compte personnel · accès réservé aux adresses ECE</p>',unsafe_allow_html=True)





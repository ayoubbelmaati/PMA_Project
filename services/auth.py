"""Authentification Supabase et contrôle des domaines ECE."""
import re
import streamlit as st
from supabase import create_client as supabase_create_client
ALLOWED_DOMAINS = {"edu.ece.fr", "ece.fr"}
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
class AuthError(Exception):
    """Erreur présentable à l'utilisateur."""
def normalize_email(email: str) -> str: return email.strip().lower()
def is_ece_email(email: str) -> bool:
    email = normalize_email(email)
    return bool(EMAIL_RE.fullmatch(email)) and email.rsplit("@", 1)[-1] in ALLOWED_DOMAINS
def _secrets():
    try: return str(st.secrets["SUPABASE_URL"]), str(st.secrets["SUPABASE_ANON_KEY"])
    except (KeyError, FileNotFoundError) as exc: raise AuthError("Configure SUPABASE_URL et SUPABASE_ANON_KEY dans les secrets Streamlit.") from exc
def create_client(access_token=None, refresh_token=None):
    client = supabase_create_client(*_secrets())
    if access_token and refresh_token: client.auth.set_session(access_token, refresh_token)
    return client
def _error(exc):
    msg = str(exc); low = msg.lower()
    if "invalid login credentials" in low: return "Email ou mot de passe incorrect."
    if "email not confirmed" in low: return "Confirme ton email avec le code reçu avant de te connecter."
    if "already registered" in low: return "Un compte existe déjà pour cette adresse. Connecte-toi."
    if "rate limit" in low or "too many requests" in low: return "Trop de tentatives. Attends avant de réessayer."
    return msg[:240] or "L'authentification a échoué. Réessaie."
def signup(email, password):
    email = normalize_email(email)
    if not is_ece_email(email): raise AuthError("Utilise une adresse se terminant par @ece.fr ou @edu.ece.fr.")
    if len(password) < 8: raise AuthError("Le mot de passe doit contenir au moins 8 caractères.")
    try: return create_client().auth.sign_up({"email": email, "password": password})
    except Exception as exc: raise AuthError(_error(exc)) from exc
def confirm_signup(email, code):
    if len(code.strip()) != 8 or not code.strip().isdigit(): raise AuthError("Saisis le code à 8 chiffres reçu par email.")
    try: return create_client().auth.verify_otp({"email": normalize_email(email), "token": code.strip(), "type": "email"})
    except Exception as exc: raise AuthError(_error(exc)) from exc
def resend_signup_code(email):
    try: return create_client().auth.resend({"type": "signup", "email": normalize_email(email)})
    except Exception as exc: raise AuthError(_error(exc)) from exc
def login(email, password):
    email = normalize_email(email)
    if not is_ece_email(email): raise AuthError("Utilise une adresse se terminant par @ece.fr ou @edu.ece.fr.")
    try: return create_client().auth.sign_in_with_password({"email": email, "password": password})
    except Exception as exc: raise AuthError(_error(exc)) from exc
def user_dict(user):
    if user is None: raise AuthError("Supabase n'a pas retourné de compte utilisateur.")
    return {"id": str(user.id), "email": user.email or "", "user_metadata": user.user_metadata or {}}



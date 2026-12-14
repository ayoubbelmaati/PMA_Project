"""Sessions Supabase persistées dans un cookie chiffré."""
import json
import streamlit as st
from cryptography.fernet import Fernet
from extra_streamlit_components import CookieManager
from services import auth

COOKIE = "pma_auth_session"
COOKIE_DAYS = 30

def cookie_manager():
    manager=st.session_state.get("_cookie_manager")
    if manager is None:
        manager=CookieManager(key="pma-auth-cookie-manager")
        st.session_state["_cookie_manager"]=manager
    return manager

def _fernet():
    try: return Fernet(str(st.secrets["SESSION_COOKIE_KEY"]).encode("ascii"))
    except Exception as exc: raise auth.AuthError("Configure SESSION_COOKIE_KEY dans les secrets Streamlit.") from exc

def _save(client):
    session=client.auth.get_session()
    if not session: raise auth.AuthError("La session a expiré. Reconnecte-toi.")
    tokens={"access_token":session.access_token,"refresh_token":session.refresh_token}
    if st.session_state.get("_saved_auth_tokens")==tokens: return
    encrypted=_fernet().encrypt(json.dumps(tokens,separators=(",",":")).encode()).decode("ascii")
    cookie_manager().set(COOKIE,encrypted,key="pma-auth-"+str(hash(encrypted)),path="/",
        max_age=COOKIE_DAYS*86400,secure=str(st.context.url).lower().startswith("https://"),same_site="lax")
    st.session_state["_saved_auth_tokens"]=tokens

def establish(client,user):
    st.session_state.pop("auth_logged_out",None)
    st.session_state.pop("_delete_auth_cookie",None)
    st.session_state["auth_client"]=client
    st.session_state["auth_user"]=auth.user_dict(user)

def flush_logout_cookie():
    if st.session_state.pop("_delete_auth_cookie",False):
        try: cookie_manager().delete(COOKIE,key="pma-auth-cookie-delete")
        except Exception: pass

def restore():
    client=st.session_state.get("auth_client")
    if client is not None:
        try:
            client.auth.get_session()
            _save(client)
            return True
        except Exception:
            clear(revoke=False)
            return False
    raw=cookie_manager().get_all().get(COOKIE)
    if not raw: return False
    try:
        tokens=json.loads(_fernet().decrypt(str(raw).encode("ascii")))
        client=auth.create_client(tokens["access_token"],tokens["refresh_token"])
        user=client.auth.get_user().user
        if not user: raise ValueError("Session utilisateur absente")
        establish(client,user)
        _save(client)
        return True
    except Exception:
        clear(revoke=False)
        return False

def current_client():
    client=st.session_state.get("auth_client")
    if client is None: raise auth.AuthError("Connecte-toi pour continuer.")
    return client

def current_user():
    user=st.session_state.get("auth_user")
    if not user: raise auth.AuthError("Connecte-toi pour continuer.")
    return user

def clear(revoke=True):
    client=st.session_state.get("auth_client")
    if revoke and client is not None:
        try: client.auth.sign_out({"scope":"local"})
        except Exception: pass
    for key in ("auth_client","auth_user","conv_id","pending","signup_email","_saved_auth_tokens","active_project_id","project_id_for_chat"):
        st.session_state.pop(key,None)
    st.session_state["auth_logged_out"]=True
    st.session_state["_delete_auth_cookie"]=True

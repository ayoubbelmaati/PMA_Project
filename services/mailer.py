"""Envoi d'emails (SMTP). Config via .streamlit/secrets.toml ou variables d'environnement."""
import html
import os
import smtplib
import ssl
from email.message import EmailMessage


class MailError(Exception):
    pass


def _secret(name: str, default=None):
    value = None
    try:
        import streamlit as st
        value = st.secrets.get(name)
    except Exception:
        pass
    if value in (None, ""):
        value = os.environ.get(name)
    return default if value in (None, "") else value


get_secret = _secret  # lecture des secrets, réutilisée par auth.py


def _build(to: str, first_name: str, code: str, sender: str) -> EmailMessage:
    name = html.escape(first_name)
    msg = EmailMessage()
    msg["Subject"] = f"{code} - ton code de confirmation PMA"
    msg["From"] = sender
    msg["To"] = to
    msg.set_content(f"Bonjour {first_name},\n\nTon code de confirmation PMA : {code}\n"
                    "Il est valable 10 minutes. Si tu n'es pas à l'origine de cette demande, "
                    "ignore cet email.\n")
    msg.add_alternative(f"""\
<div style="font-family:Arial,sans-serif;max-width:480px;margin:auto;padding:24px;color:#1F1230">
  <h2 style="color:#5D0282;margin:0 0 16px">PMA</h2>
  <p>Bonjour {name},</p>
  <p>Voici ton code de confirmation :</p>
  <p style="font-size:32px;letter-spacing:8px;font-weight:bold;background:#EFE6F6;
     padding:16px;text-align:center;border-radius:12px;margin:16px 0">{code}</p>
  <p style="color:#6E6479;font-size:13px">Ce code est valable 10 minutes. Si tu n'es pas à
  l'origine de cette demande, ignore cet email.</p>
</div>""", subtype="html")
    return msg


def send_otp(to: str, first_name: str, code: str) -> None:
    host = _secret("SMTP_HOST")
    if not host:
        if str(_secret("DEV_MODE", "false")).lower() == "true":
            print(f"[DEV_MODE] Code de confirmation pour {to} : {code}", flush=True)
            return
        raise MailError("SMTP non configuré")

    port = int(_secret("SMTP_PORT", 587))
    user, password = _secret("SMTP_USER"), _secret("SMTP_PASSWORD")
    msg = _build(to, first_name, code, _secret("SMTP_FROM", user))
    ctx = ssl.create_default_context()
    try:
        if port == 465:
            with smtplib.SMTP_SSL(host, port, timeout=15, context=ctx) as s:
                if user:
                    s.login(user, password)
                s.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=15) as s:
                s.starttls(context=ctx)
                if user:
                    s.login(user, password)
                s.send_message(msg)
    except Exception as e:
        raise MailError(str(e)) from e
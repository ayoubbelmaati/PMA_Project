"""Logique d'authentification : inscription par OTP email, connexion, verrouillage."""
import hashlib
import hmac
import logging
import math
import os
import re
import secrets
import time

from database import users
from services import mailer

log = logging.getLogger("pma.auth")

ALLOWED_DOMAINS = ("edu.ece.fr", "ece.fr")  # domaines email ECE autorisés
OTP_TTL = 600            # validité du code : 10 min
OTP_MAX_ATTEMPTS = 5     # essais de code avant d'annuler l'inscription
RESEND_COOLDOWN = 60     # secondes entre deux envois
MIN_PASSWORD = 8
MAX_FAILED_LOGINS = 5    # puis blocage temporaire
LOCK_SECONDS = 300

EMAIL_RE = re.compile(r"^[\w.+-]+@([\w-]+\.)+[a-z]{2,}$", re.I)
PBKDF2_ITER = 600_000


class AuthError(Exception):
    """Message sans danger à afficher à l'utilisateur."""


# ---------- Utilitaires ----------
def normalize_email(email: str) -> str:
    return email.strip().lower()


def is_ece_email(email: str) -> bool:
    return bool(EMAIL_RE.match(email)) and email.split("@")[-1] in ALLOWED_DOMAINS


# MODE TEST : mets True pour accepter n'importe quel email à l'inscription.
# Remets False (et ne mets pas ALLOW_ANY_EMAIL dans secrets.toml) pour réactiver la restriction ECE.
TEST_ANY_EMAIL = True


def _allow_any_email() -> bool:
    """Vrai si TEST_ANY_EMAIL est True, ou si ALLOW_ANY_EMAIL = true dans secrets.toml."""
    if TEST_ANY_EMAIL:
        return True
    return str(mailer.get_secret("ALLOW_ANY_EMAIL", "false")).lower() == "true"


def is_allowed_email(email: str) -> bool:
    if not EMAIL_RE.match(email):
        return False
    return _allow_any_email() or email.split("@")[-1] in ALLOWED_DOMAINS


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, PBKDF2_ITER)
    return f"pbkdf2_sha256${PBKDF2_ITER}${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, iters, salt_hex, dk_hex = stored.split("$")
        dk = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), int(iters))
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(dk.hex(), dk_hex)


_DUMMY_HASH = hash_password("mot-de-passe-factice")  # égalise le temps si l'email est inconnu


def _new_otp() -> tuple[str, str, str]:
    code = f"{secrets.randbelow(10 ** 6):06d}"
    salt = secrets.token_hex(8)
    return code, hashlib.sha256((salt + code).encode()).hexdigest(), salt


def _otp_matches(code: str, salt: str, expected: str) -> bool:
    return hmac.compare_digest(hashlib.sha256((salt + code).encode()).hexdigest(), expected)


# ---------- Inscription ----------
def start_signup(first_name: str, last_name: str, email: str, password: str) -> str:
    first_name, last_name, email = first_name.strip(), last_name.strip(), normalize_email(email)
    if not first_name or not last_name:
        raise AuthError("Renseigne ton prénom et ton nom.")
    if len(first_name) > 50 or len(last_name) > 50:
        raise AuthError("Prénom ou nom trop long.")
    if not is_allowed_email(email):
        raise AuthError("Cette adresse n’est pas une adresse ECE. Utilise prenom.nom@edu.ece.fr.")
    if len(password) < MIN_PASSWORD:
        raise AuthError(f"Le mot de passe doit contenir au moins {MIN_PASSWORD} caractères.")
    if users.get_user(email):
        raise AuthError("Un compte existe déjà avec cet email. Connecte-toi.")
    if _allow_any_email():
        log.warning("ALLOW_ANY_EMAIL actif : la restriction ECE est désactivée (mode test).")

    code, otp_hash, salt = _new_otp()
    users.save_pending(email, first_name, last_name, hash_password(password),
                       otp_hash, salt, time.time() + OTP_TTL)
    try:
        mailer.send_otp(email, first_name, code)
    except mailer.MailError as e:
        log.error("Échec d'envoi de l'email à %s : %s", email, e)
        users.delete_pending(email)
        raise AuthError("Impossible d’envoyer l’email de confirmation. Réessaie dans un instant.")
    return email


def resend_otp(email: str) -> None:
    pending = users.get_pending(email)
    if not pending:
        raise AuthError("Ton inscription a expiré. Recommence-la.")
    wait = math.ceil(RESEND_COOLDOWN - (time.time() - pending["last_sent"]))
    if wait > 0:
        raise AuthError(f"Attends {wait} s avant de demander un nouveau code.")
    code, otp_hash, salt = _new_otp()
    try:
        mailer.send_otp(email, pending["first_name"], code)
    except mailer.MailError as e:
        log.error("Échec d'envoi de l'email à %s : %s", email, e)
        raise AuthError("Impossible d’envoyer l’email de confirmation. Réessaie dans un instant.")
    users.update_pending_otp(email, otp_hash, salt, time.time() + OTP_TTL)


def verify_signup(email: str, code: str) -> None:
    pending = users.get_pending(email)
    if not pending or pending["expires"] < time.time():
        users.delete_pending(email)
        raise AuthError("Le code a expiré. Recommence l’inscription.")
    if pending["attempts"] >= OTP_MAX_ATTEMPTS:
        users.delete_pending(email)
        raise AuthError("Trop d’essais. Recommence l’inscription.")
    if not _otp_matches(code.strip(), pending["otp_salt"], pending["otp_hash"]):
        users.bump_pending_attempts(email)
        left = OTP_MAX_ATTEMPTS - pending["attempts"] - 1
        if left <= 0:
            users.delete_pending(email)
            raise AuthError("Trop d’essais. Recommence l’inscription.")
        raise AuthError(f"Code incorrect. Il te reste {left} essai{'s' if left > 1 else ''}.")
    created = users.create_user(email, pending["first_name"], pending["last_name"],
                                pending["password_hash"])
    users.delete_pending(email)
    if not created:
        raise AuthError("Un compte existe déjà avec cet email. Connecte-toi.")


# ---------- Connexion ----------
def login(email: str, password: str) -> dict:
    email = normalize_email(email)
    user = users.get_user(email)
    now = time.time()
    if user and user["locked_until"] > now:
        minutes = math.ceil((user["locked_until"] - now) / 60)
        raise AuthError(f"Trop de tentatives. Réessaie dans {minutes} min.")
    ok = verify_password(password, user["password_hash"] if user else _DUMMY_HASH)
    if not user or not ok:
        if user:
            users.register_failure(email, MAX_FAILED_LOGINS, LOCK_SECONDS)
        raise AuthError("Email ou mot de passe incorrect.")
    users.reset_failures(email)
    return user
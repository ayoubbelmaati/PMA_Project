"""Design system PMA : CSS global + logo. Appelé par login.py et chat.py."""
import base64
from functools import lru_cache
from pathlib import Path

import streamlit as st

ASSETS = Path(__file__).resolve().parent.parent / "assets"
_MIME = {".png": "image/png", ".svg": "image/svg+xml", ".jpg": "image/jpeg",
         ".jpeg": "image/jpeg", ".webp": "image/webp"}

# Couleur principale : #5D0282. Barres de Gantt : menthe, ambre, lavande.
_BASE = r"""
@import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,600;12..96,700&family=Instrument+Sans:wght@400;500;600&display=swap');
:root{--ink:#1F1230;--paper:#F8F5FB;--line:#E6DDEE;--muted:#6E6479;--tint:#EFE6F6;--primary:#5D0282;--mint:#2DD4B0;--amber:#F5B942}
.stApp{background:var(--paper);color:var(--ink)}
.stApp, .stApp p, .stApp label, .stApp input, .stApp textarea, .stApp button{font-family:'Instrument Sans',system-ui,-apple-system,'Segoe UI',sans-serif}
.pma-title{font-family:'Bricolage Grotesque','Instrument Sans',system-ui,sans-serif;font-weight:700;letter-spacing:-.025em;line-height:1.08;color:var(--ink)}
.pma-display{font-family:'Bricolage Grotesque','Instrument Sans',system-ui,sans-serif;font-weight:700;letter-spacing:-.02em}
header[data-testid="stHeader"]{background:transparent}
#MainMenu, footer, [data-testid="stAppDeployButton"], [data-testid="stMainMenu"]{display:none!important}

/* Boutons */
.stApp button[data-testid^="stBaseButton"]{border-radius:12px;font-weight:600;transition:border-color .15s,background-color .15s,color .15s}
[data-testid="stFormSubmitButton"] button{height:48px;width:100%}

/* Champs */
[data-testid="stTextInput"] label p{font-weight:500;font-size:.9rem;color:var(--ink)}
[data-testid="stTextInput"] [data-baseweb="input"]{background:#fff!important;border:1px solid var(--line)!important;border-radius:12px!important;min-height:48px;box-shadow:none!important}
[data-testid="stTextInput"] [data-baseweb="input"]:focus-within{border-color:var(--primary)!important;box-shadow:0 0 0 3px rgba(93,2,130,.16)!important}
[data-testid="stTextInput"] input{background:transparent!important}
[data-testid="stForm"]{border:none!important;padding:0!important;background:transparent!important}
[data-testid="stAlert"]{border-radius:12px}

.pma-brand{display:flex;align-items:center;gap:.6rem;font-size:1.25rem;color:var(--ink)}
"""

_LOGIN = r"""
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], [data-testid="collapsedControl"], [data-testid="stExpandSidebarButton"]{display:none!important}
.block-container{max-width:1120px;padding-top:2.5vh}

/* Panneau gauche : planning de projet, aux couleurs de la marque */
.pma-hero{position:relative;overflow:hidden;background-color:var(--primary);background-image:repeating-linear-gradient(90deg,rgba(255,255,255,.07) 0 1px,transparent 1px 72px);color:#fff;border-radius:28px;padding:2.2rem 2.2rem 2.4rem;min-height:640px;display:flex;flex-direction:column;justify-content:space-between;gap:2rem}
.pma-hero-top{font-size:1rem;font-weight:500;color:rgba(255,255,255,.8)}
.pma-hero .pma-title{color:#fff;font-size:2.35rem;max-width:15em}
.pma-hero-p{color:rgba(255,255,255,.8);margin:1rem 0 0;max-width:34em;line-height:1.55}
.gantt{display:grid;gap:.75rem}
.g-weeks,.g-row{display:grid;grid-template-columns:104px 1fr;gap:.8rem;align-items:center}
.g-weeks{font-size:.75rem;color:rgba(255,255,255,.55)}
.g-weeks>div{display:grid;grid-template-columns:repeat(6,1fr)}
.g-row>span{font-size:.85rem;color:rgba(255,255,255,.85)}
.g-track{position:relative;height:14px;background:repeating-linear-gradient(90deg,rgba(255,255,255,.16) 0 1px,transparent 1px calc(100%/6))}
.g-bar{position:absolute;top:0;height:100%;border-radius:7px;transform-origin:left;animation:g-grow .8s cubic-bezier(.2,.8,.2,1) both}
.g-ms{position:absolute;top:-1px;width:16px;height:16px;background:var(--amber);border-radius:3px;transform:translateX(-50%) rotate(45deg);animation:g-pop .4s ease 1.2s both}
@keyframes g-grow{from{transform:scaleX(0)}}
@keyframes g-pop{from{opacity:0;transform:translateX(-50%) rotate(45deg) scale(.4)}}
@media (prefers-reduced-motion:reduce){.g-bar,.g-ms{animation:none}}

/* Colonne droite : logo + formulaire */
.st-key-loginbox{padding:3rem 0 0 1rem;max-width:400px}
.pma-switch{color:var(--muted);font-size:.9rem;margin:1.6rem 0 .5rem}
.st-key-to_signup button, .st-key-to_login button, .st-key-resend button, .st-key-edit_email button{background:#fff;border:1px solid var(--line);color:var(--ink);box-shadow:none;min-height:2.8rem}
.st-key-to_signup button:hover, .st-key-to_login button:hover, .st-key-resend button:hover, .st-key-edit_email button:hover{border-color:var(--primary);color:var(--primary);background:#fff}
[data-testid="stTextInput"] input[aria-label="Code de confirmation"]{letter-spacing:.35em;font-size:1.3rem;text-align:center}
.pma-form-logo{margin-bottom:1.3rem}
.pma-form-title{font-size:1.9rem;margin-bottom:.35rem}
.pma-form-sub{color:var(--muted);margin:0 0 1.6rem}
.pma-foot{color:var(--muted);font-size:.85rem;margin-top:1.2rem}
@media (max-width:640px){
  .pma-hero{display:none}
  .st-key-loginbox{padding:.5rem 0 0 0;max-width:100%}
}
"""

_CHAT = r"""
/* Colonne de conversation + zone de saisie : même largeur, centrées */
.block-container, [data-testid="stMainBlockContainer"]{max-width:820px!important;margin-left:auto!important;margin-right:auto!important;padding:2rem 1.5rem 6rem!important}
[data-testid="stBottomBlockContainer"]{max-width:820px!important;margin-left:auto!important;margin-right:auto!important;padding-left:1.5rem!important;padding-right:1.5rem!important}
@media (max-width:640px){
  .block-container, [data-testid="stMainBlockContainer"], [data-testid="stBottomBlockContainer"]{padding-left:1rem!important;padding-right:1rem!important}
}

/* Barre latérale : compte + historique */
[data-testid="stSidebar"]{background:#fff;border-right:1px solid var(--line)}
[data-testid="stSidebarUserContent"]{padding-top:1rem}
.pma-acct{display:flex;align-items:center;gap:.65rem;min-width:0;margin:.9rem 0 .3rem}
.pma-avatar{flex:none;width:34px;height:34px;border-radius:50%;background:var(--primary);color:#fff;display:grid;place-items:center;font-weight:600}
.pma-mail{min-width:0;font-size:.9rem;font-weight:500;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.st-key-logout button{min-height:2.2rem;background:transparent;border:1px solid var(--line);color:var(--muted);box-shadow:none}
.st-key-logout button:hover{border-color:var(--primary);color:var(--primary);background:transparent}
.st-key-newchat{margin-top:.9rem}
.pma-side-label{color:var(--muted);font-size:.82rem;margin:1.2rem 0 .3rem;padding-left:.2rem}
.pma-side-empty{color:var(--muted);font-size:.88rem;padding-left:.2rem}
[class*="st-key-conv_"] button, [class*="st-key-convactive_"] button{justify-content:flex-start;text-align:left;background:transparent;border:none;box-shadow:none;color:var(--ink);font-weight:500;min-height:2.4rem;padding:.4rem .7rem}
[class*="st-key-conv_"] button div, [class*="st-key-convactive_"] button div{justify-content:flex-start;width:100%}
[class*="st-key-conv_"] button p, [class*="st-key-convactive_"] button p{width:100%;text-align:left;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
[class*="st-key-conv_"] button:hover{background:var(--tint);color:var(--ink)}
[class*="st-key-convactive_"] button{background:var(--tint);color:var(--primary);font-weight:600}

/* Accueil */
.pma-hello{padding:3rem 0 1.4rem}
.pma-hello .pma-title{font-size:2.3rem;margin-bottom:.7rem}
.pma-hello p{color:var(--muted);max-width:46ch;margin:0;line-height:1.55}
.st-key-suggest button{justify-content:flex-start;text-align:left;min-height:68px;padding:1rem 1.1rem;background:#fff;border:1px solid var(--line);color:var(--ink);box-shadow:none}
.st-key-suggest button:hover{border-color:var(--primary);color:var(--primary);background:#fff}

/* Conversation (style ChatGPT / Claude) : ta question à droite en bulle, la réponse de PMA à gauche sans bulle */
.msg-user{display:flex;justify-content:flex-end;margin:1.1rem 0 .4rem}
.msg-user .bubble{max-width:80%;background:var(--tint);color:var(--ink);padding:.7rem 1.1rem;border-radius:18px 18px 4px 18px;line-height:1.6;word-break:break-word}
[class*="st-key-msg_ai_"]{position:relative;padding-left:2.5rem;margin:.2rem 0 1.5rem}
[class*="st-key-msg_ai_"]::before{content:"";position:absolute;left:0;top:.15rem;width:28px;height:28px;background:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='9' fill='%235D0282'/%3E%3Crect x='6' y='8' width='13' height='4' rx='2' fill='%232DD4B0'/%3E%3Crect x='11' y='14' width='15' height='4' rx='2' fill='%23F5B942'/%3E%3Crect x='8' y='20' width='11' height='4' rx='2' fill='%23F3E8FA'/%3E%3C/svg%3E") center/contain no-repeat}
[class*="st-key-msg_ai_"] p, [class*="st-key-msg_ai_"] li{line-height:1.7;font-size:1rem}
@media (max-width:640px){
  .msg-user .bubble{max-width:90%}
  [class*="st-key-msg_ai_"]{padding-left:2.2rem}
}

/* Sources */
.srcs{display:flex;flex-wrap:wrap;align-items:center;gap:.4rem;margin-top:.6rem}
.srcs-l{color:var(--muted);font-size:.8rem;margin-right:.15rem}
.src{background:#fff;border:1px solid var(--line);border-radius:999px;padding:.15rem .7rem;font-size:.8rem;color:var(--ink)}

/* Zone de saisie */
[data-testid="stBottom"]>div{background:var(--paper)}
[data-testid="stChatInput"]{background:#fff;border:1px solid var(--line);border-radius:18px;box-shadow:0 8px 30px rgba(31,18,48,.08)}
[data-testid="stChatInput"]:focus-within{border-color:var(--primary);box-shadow:0 8px 30px rgba(93,2,130,.14)}
[data-testid="stChatInput"] [data-baseweb="textarea"], [data-testid="stChatInput"] textarea{background:transparent!important;border:none!important}
"""


@lru_cache(maxsize=None)
def logo(size: int = 30, bg: str = "#5D0282") -> str:
    """Logo : ton fichier assets/logo.(png|svg|jpg|webp) s'il existe, sinon logo PMA par défaut."""
    for ext, mime in _MIME.items():
        path = ASSETS / f"logo{ext}"
        if path.exists():
            b64 = base64.b64encode(path.read_bytes()).decode()
            return (f'<img src="data:{mime};base64,{b64}" alt="Logo" '
                    f'style="height:{size}px;width:auto;object-fit:contain;display:block">')
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 32 32" xmlns="http://www.w3.org/2000/svg">'
            f'<rect width="32" height="32" rx="9" fill="{bg}"/>'
            '<rect x="6" y="8" width="13" height="4" rx="2" fill="#2DD4B0"/>'
            '<rect x="11" y="14" width="15" height="4" rx="2" fill="#F5B942"/>'
            '<rect x="8" y="20" width="11" height="4" rx="2" fill="#F3E8FA"/></svg>')


def inject_css(page: str) -> None:
    extra = _LOGIN if page == "login" else _CHAT
    st.markdown("<style>" + _BASE + extra + "</style>", unsafe_allow_html=True)
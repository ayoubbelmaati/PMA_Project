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
.st-key-sidebar-brand{position:fixed!important;top:.7rem!important;left:1rem!important;right:auto!important;width:132px!important;z-index:1000!important;background:transparent!important;padding:0!important;margin:0!important}
.pma-nav-label{font-size:.76rem;font-weight:600;letter-spacing:.06em;text-transform:uppercase;color:var(--muted);margin:2.2rem 0 .55rem .25rem}
[class*="st-key-nav_"] button{justify-content:flex-start;text-align:left;min-height:2.65rem}
[class*="st-key-nav_"] button div{justify-content:flex-start;width:100%}
[data-testid="stSidebar"]{background:#fff;border-right:1px solid var(--line);min-width:270px!important;max-width:280px!important}
[data-testid="stSidebarCollapseButton"] button,[data-testid="stSidebarExpandButton"] button,[data-testid="stExpandSidebarButton"] button{width:2.35rem!important;height:2.35rem!important;border-radius:10px!important;display:grid!important;place-items:center!important;z-index:1100!important}
[data-testid="stSidebarUserContent"]{padding-top:1rem}
[data-testid="stSidebarUserContent"]>div[data-testid="stVerticalBlock"]{min-height:calc(100vh - 2rem);display:flex;flex-direction:column}
.pma-acct{display:flex;align-items:center;gap:.65rem;min-width:0;margin:.9rem 0 .3rem}
.pma-avatar{flex:none;width:34px;height:34px;border-radius:50%;background:var(--primary);color:#fff;display:grid;place-items:center;font-weight:600}
.pma-mail{min-width:0;font-size:.9rem;font-weight:500;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.st-key-logout button{min-height:2.2rem;background:transparent;border:1px solid var(--line);color:var(--muted);box-shadow:none}
.st-key-logout button:hover{border-color:var(--primary);color:var(--primary);background:transparent}
.st-key-sidebar-profile{position:fixed!important;left:1rem!important;right:auto!important;bottom:1rem!important;z-index:1000!important;width:min(248px,calc(100vw - 2rem))!important;box-sizing:border-box!important;background:transparent!important;padding:0!important;margin:0!important;box-shadow:none!important;border:0!important}
.st-key-sidebar-profile>div[data-testid="stVerticalBlock"]{gap:.4rem!important;background:transparent!important}
.st-key-sidebar-profile .pma-acct{width:100%;box-sizing:border-box;margin:0 0 .1rem!important;border:1px solid #E8EBF2!important;border-radius:14px!important;background:#F7F8FC!important}
.st-key-sidebar-profile .pma-mail{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.st-key-sidebar-profile .st-key-logout{margin-top:.3rem!important}
.st-key-sidebar-profile .st-key-logout button{width:100%;min-height:2.35rem!important;border-radius:12px!important;background:#fff!important}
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

/* Accueil du chat */
.pma-hello{padding:3rem 0 1.4rem}
.pma-hello .pma-title{font-size:2.3rem;margin-bottom:.7rem}
.pma-hello p{color:var(--muted);max-width:46ch;margin:0;line-height:1.55}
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

_WORKSPACE = r"""
.block-container, [data-testid="stMainBlockContainer"]{max-width:1120px!important;margin-left:auto!important;margin-right:auto!important;padding:2rem 1.5rem 4rem!important}
.pma-page-title{font-family:'Bricolage Grotesque','Instrument Sans',system-ui,sans-serif;font-size:2rem;font-weight:700;letter-spacing:-.025em;color:var(--ink);margin-bottom:.2rem}
[data-testid="stMetric"]{background:#fff;border:1px solid var(--line);border-radius:16px;padding:1rem 1.1rem}
[data-testid="stExpander"]{background:#fff;border:1px solid var(--line);border-radius:14px}
[data-testid="stForm"]{background:#fff;border:1px solid var(--line);border-radius:16px;padding:1rem!important}
"""

# Surcouche visuelle commune, sans modifier les widgets ni leur comportement.
_PREMIUM = r"""
:root{--ink:#172033;--paper:#F5F7FB;--line:#E4E8F0;--muted:#758096;--tint:#F1EAF8;--primary:#5B168B;--mint:#10A8A0;--amber:#F2A93B;--surface:#fff;--shadow:0 18px 48px rgba(27,35,57,.08)}
.stApp{background:radial-gradient(ellipse at 82% 0%,rgba(16,168,160,.07),transparent 30%),radial-gradient(ellipse at 6% 20%,rgba(91,22,139,.06),transparent 27%),var(--paper)}
.block-container,[data-testid="stMainBlockContainer"]{max-width:1360px!important;padding-top:2.4rem!important;padding-bottom:4rem!important}
h1,h2,h3{color:var(--ink);letter-spacing:-.035em!important}
h1{font-family:'Bricolage Grotesque','Instrument Sans',sans-serif!important;font-size:clamp(2rem,3vw,2.7rem)!important;font-weight:700!important}
h2{font-size:1.55rem!important;font-weight:700!important}
[data-testid="stCaptionContainer"]{color:var(--muted)}
.stApp button[data-testid^="stBaseButton"]{border-radius:13px;min-height:2.65rem;transition:transform .18s ease,box-shadow .18s ease,border-color .18s ease}
.stApp button[data-testid^="stBaseButton"]:hover{transform:translateY(-1px);box-shadow:0 8px 20px rgba(35,25,55,.10)}
.stApp button[kind="primary"]{background:linear-gradient(115deg,#5B168B,#7625A6);border:0;box-shadow:0 8px 18px rgba(91,22,139,.2)}
[data-testid="stTextInput"] [data-baseweb="input"],[data-testid="stTextArea"] [data-baseweb="textarea"]{background:#fff!important;border:1px solid #DCE2EC!important;border-radius:13px!important;transition:border-color .15s,box-shadow .15s}
[data-testid="stTextInput"] [data-baseweb="input"]:focus-within,[data-testid="stTextArea"] [data-baseweb="textarea"]:focus-within{border-color:var(--mint)!important;box-shadow:0 0 0 3px rgba(16,168,160,.13)!important}
[data-testid="stMetric"]{background:linear-gradient(150deg,#fff,#FBFCFF)!important;border:1px solid var(--line)!important;border-radius:18px!important;box-shadow:0 8px 24px rgba(27,35,57,.045);transition:transform .18s,box-shadow .18s}
[data-testid="stMetric"]:hover{transform:translateY(-2px);box-shadow:var(--shadow)}
[data-testid="stExpander"],[data-testid="stVerticalBlockBorderWrapper"]{border-color:var(--line)!important;border-radius:18px!important}
[data-testid="stSidebar"]{background:rgba(255,255,255,.96)!important;border-right:1px solid #E8EBF2!important}
.pma-brand{font-size:1.35rem!important}
.pma-nav-label{letter-spacing:.11em!important;color:#8A92A4!important}
[class*="st-key-nav_"] button{min-height:3rem!important;border-radius:13px!important}
.pma-acct{padding:.75rem .65rem;background:#F7F8FC;border:1px solid #EDF0F5;border-radius:14px}
.pma-avatar{background:linear-gradient(140deg,#5B168B,#8C48B4)!important;box-shadow:0 5px 12px rgba(91,22,139,.2)}
.st-key-logout button{border-radius:12px!important}
.pma-hello{padding:5rem 0 1.8rem!important}
.pma-hello .pma-title{font-size:clamp(2.4rem,5vw,3.8rem)!important;letter-spacing:-.05em!important}
.pma-hello p{font-size:1.05rem!important}
.msg-user .bubble{box-shadow:0 5px 16px rgba(38,28,54,.05)}
[class*="st-key-msg_ai_"]{padding-top:.25rem}
[data-testid="stChatInput"]{border-radius:20px!important;border-color:#E4E6EE!important;box-shadow:0 12px 35px rgba(30,27,43,.10)!important}
.st-key-loginbox{width:100%;max-width:520px!important;min-height:560px;box-sizing:border-box;padding:3rem!important;border:1px solid rgba(255,255,255,.8);border-radius:28px;background:rgba(255,255,255,.96);box-shadow:0 28px 80px rgba(26,28,48,.12);backdrop-filter:blur(16px);display:flex;flex-direction:column;justify-content:center;margin-inline:auto}
.st-key-loginbox [data-testid="stImage"]{display:flex;justify-content:center;margin-bottom:1.2rem}
.st-key-loginbox .pma-form-logo{text-align:center;margin-bottom:1.8rem}
.st-key-loginbox .pma-form-logo svg{margin-inline:auto}
.st-key-loginbox [data-testid="stTabs"]{width:100%}
.st-key-loginbox [data-testid="stForm"]{width:100%}
.pma-hero{background:linear-gradient(145deg,#241337 0%,#4D1B70 48%,#087E83 130%)!important;border:1px solid rgba(255,255,255,.16);box-shadow:0 30px 80px rgba(45,24,66,.22);border-radius:32px!important;min-height:min(760px,88vh)!important;padding:clamp(2rem,4vw,4rem)!important}
.pma-hero:after{content:"";position:absolute;inset:auto -12% -25% 35%;height:54%;border-radius:50%;background:radial-gradient(ellipse,rgba(16,200,183,.2),transparent 68%);pointer-events:none}
.pma-hero-top{position:relative;z-index:1;text-transform:uppercase;letter-spacing:.15em;font-size:.78rem!important}
.pma-hero .pma-title{font-size:clamp(2.5rem,4vw,4rem)!important;line-height:1.05!important;max-width:11em!important}
.pma-hero-p{font-size:1.05rem!important;line-height:1.7!important}
.pma-form-title{font-size:2rem!important}
.pma-form-sub{line-height:1.6}
.pma-foot{padding-top:1rem;border-top:1px solid var(--line)}
@media(max-width:900px){.block-container,[data-testid="stMainBlockContainer"]{padding:1.4rem 1rem 3rem!important}.st-key-loginbox{min-height:unset;padding:2rem!important}.pma-hero{min-height:unset!important}}
@media(prefers-reduced-motion:reduce){*,*::before,*::after{scroll-behavior:auto!important;transition:none!important;animation:none!important}}
"""

_CHAT_ALIGNMENT = r"""
/* Même colonne centrée pour le fil de discussion et la saisie. */
.block-container,[data-testid="stMainBlockContainer"]{width: min(100% - 3rem, 1020px)!important;max-width:1020px!important;margin-left:auto!important;margin-right:auto!important;padding-left:1rem!important;padding-right:1rem!important}
[data-testid="stBottomBlockContainer"]{width:min(100% - 3rem, 1020px)!important;max-width:1020px!important;margin-left:auto!important;margin-right:auto!important;padding:0 1rem 1.5rem!important;box-sizing:border-box!important}
[data-testid="stBottomBlockContainer"]>div{width:100%!important;max-width:none!important;margin:0!important}
[data-testid="stChatInput"]{width:100%!important;max-width:none!important;box-sizing:border-box!important}
@media(max-width:640px){.block-container,[data-testid="stMainBlockContainer"],[data-testid="stBottomBlockContainer"]{width:100%!important;max-width:100%!important;padding-left:1rem!important;padding-right:1rem!important}}
"""

_WORKSPACE_WIDTH = r"""
/* Pages de gestion plus resserrées pour conserver une ligne de lecture confortable. */
.block-container,[data-testid="stMainBlockContainer"]{width:min(calc(100% - 3rem),1180px)!important;max-width:1180px!important;margin-left:auto!important;margin-right:auto!important}
@media(max-width:640px){.block-container,[data-testid="stMainBlockContainer"]{width:100%!important;max-width:100%!important;padding-left:1rem!important;padding-right:1rem!important}}
"""

_COMFORTABLE_SCALE = r"""
/* Échelle typographique et espacements adaptés à un affichage desktop à 100 %. */
.stApp{font-size:15px!important}
.stApp p,.stApp li,.stApp label,.stApp input,.stApp textarea,.stApp button{font-size:15px}
.stApp p,.stApp li{line-height:1.58}
h1{font-size:1.9rem!important;line-height:1.18!important}
h2{font-size:1.42rem!important;line-height:1.25!important}
h3{font-size:1.15rem!important;line-height:1.3!important}
.pma-page-title{font-size:1.8rem!important}
[data-testid="stSidebar"]{min-width:250px!important;max-width:280px!important}
.pma-brand{font-size:1.12rem!important}
.pma-nav-label{font-size:.68rem!important;margin-top:1.55rem!important}
[class*="st-key-nav_"] button{min-height:2.55rem!important}
.st-key-newchat button{min-height:2.7rem!important}
.pma-side-label{font-size:.82rem!important}
.pma-acct{padding:.55rem .5rem!important}
.pma-hello{padding:3.3rem 0 1.4rem!important}
.pma-hello .pma-title{font-size:2.55rem!important;line-height:1.12!important;letter-spacing:-.04em!important}
.pma-hello p{font-size:.95rem!important}
[class*="st-key-msg_ai_"] p,[class*="st-key-msg_ai_"] li{font-size:1rem!important;line-height:1.62!important}
.msg-user .bubble{font-size:.98rem!important;line-height:1.55!important;padding:.65rem .95rem!important}
[data-testid="stChatInput"] textarea{font-size:.95rem!important}
.stApp button[data-testid^="stBaseButton"]{font-size:.9rem}
@media(max-width:640px){.stApp p,.stApp li,.stApp label,.stApp input,.stApp textarea,.stApp button{font-size:14px}.pma-hello .pma-title{font-size:2rem!important}}
"""

_COMPACT_SCALE = r"""
/* Compacte l'ensemble de l'interface pour un affichage standard à 100 %. */
.block-container,[data-testid="stMainBlockContainer"]{max-width:1360px!important;padding-top:1.6rem!important;padding-bottom:2.5rem!important}
.stApp p,.stApp li,.stApp label,.stApp input,.stApp textarea,.stApp button{font-size:14px}
.stApp p,.stApp li{line-height:1.5}
h1{font-size:1.7rem!important;line-height:1.2!important}
h2{font-size:1.3rem!important;line-height:1.25!important}
h3{font-size:1.08rem!important;line-height:1.3!important}
[data-testid="stSidebar"]{min-width:270px!important;max-width:280px!important}
.pma-brand{font-size:1.05rem!important}
.pma-nav-label{font-size:.64rem!important;margin-top:1rem!important}
[class*="st-key-nav_"] button{min-height:2.35rem!important;padding:.35rem .65rem!important}
.st-key-newchat button{min-height:2.4rem!important}
.stApp button[data-testid^="stBaseButton"]{min-height:2.3rem;font-size:.86rem}
[data-testid="stFormSubmitButton"] button{height:42px!important;min-height:42px!important}
[data-testid="stTextInput"] [data-baseweb="input"]{min-height:42px!important}
[data-testid="stTextArea"] [data-baseweb="textarea"]{min-height:82px!important}
[data-testid="stMetric"]{padding:.75rem .85rem!important;border-radius:14px!important}
[data-testid="stExpander"],[data-testid="stVerticalBlockBorderWrapper"]{border-radius:14px!important}
.pma-acct{padding:.45rem!important;margin:.55rem 0 .25rem!important}
.pma-avatar{width:30px!important;height:30px!important}
.st-key-loginbox{max-width:470px!important;min-height:500px!important;padding:2.2rem!important;border-radius:22px!important}
.pma-hero{min-height:min(640px,84vh)!important;padding:2.5rem!important;border-radius:26px!important}
.pma-hero .pma-title{font-size:clamp(2.1rem,3.2vw,3.1rem)!important}
.pma-hello{padding:2.8rem 0 1.1rem!important}
.pma-hello .pma-title{font-size:2.25rem!important;line-height:1.15!important}
[class*="st-key-msg_ai_"] p,[class*="st-key-msg_ai_"] li{font-size:.95rem!important;line-height:1.55!important}
.msg-user .bubble{font-size:.93rem!important;padding:.55rem .8rem!important}
[data-testid="stChatInput"] textarea{font-size:.9rem!important}
@media(max-width:640px){.block-container,[data-testid="stMainBlockContainer"]{padding:1rem .75rem 2rem!important}.st-key-loginbox{min-height:unset!important;padding:1.4rem!important}.pma-hello .pma-title{font-size:1.8rem!important}}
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
    extra = _LOGIN if page == "login" else _CHAT if page == "chat" else _WORKSPACE
    alignment = _CHAT_ALIGNMENT if page == "chat" else ""
    workspace_width = _WORKSPACE_WIDTH if page not in {"chat", "login"} else ""
    st.markdown("<style>" + _BASE + extra + _PREMIUM + alignment + _COMFORTABLE_SCALE + _COMPACT_SCALE + workspace_width + "</style>", unsafe_allow_html=True)

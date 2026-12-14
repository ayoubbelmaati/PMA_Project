"""Page chat : barre latérale (compte, nouvelle conversation, historique) + conversation."""
import html
import json
import re

import streamlit as st
import streamlit.components.v1 as components

from components.styles import inject_css, logo
from database import history
from services import jobs            # générations en arrière-plan (RAG + Gemini)

SUGGESTIONS = [
    (":material/event_note:", "Planifier mon projet",
     "Aide-moi à construire un plan de projet avec jalons et livrables."),
    (":material/warning:", "Identifier les risques",
     "Quels sont les principaux risques de mon projet et comment les traiter ?"),
    (":material/groups:", "Préparer une réunion",
     "Aide-moi à préparer l’ordre du jour d’une réunion de suivi."),
    (":material/summarize:", "Rédiger un reporting",
     "Aide-moi à rédiger un rapport d’avancement hebdomadaire."),
]


# ---------- Actions (callbacks des boutons) ----------
def _logout():
    st.session_state.clear()


def _new_chat():
    st.session_state.conv_id = None


def _open(conv_id: str):
    st.session_state.conv_id = conv_id


def _delete(conv_id: str, user: str):
    jobs.cancel(conv_id, notice=False)       # annule une génération éventuelle
    history.delete_conversation(conv_id, user)
    if st.session_state.get("conv_id") == conv_id:
        st.session_state.conv_id = None      # retour à l'écran d'accueil


def _stop(conv_id: str):
    jobs.cancel(conv_id)


def _ask(prompt: str):
    st.session_state.pending = prompt


# ---------- Helpers d'affichage ----------
def _first_name(email: str) -> str:
    local = re.sub(r"\d+", "", email.split("@")[0])
    return re.split(r"[._-]", local)[0].capitalize() or "toi"


def _title(question: str) -> str:
    t = " ".join(question.split())
    return t if len(t) <= 40 else t[:39].rstrip() + "…"


def _sources_html(sources: list) -> str:
    chips = "".join(f'<span class="src">{html.escape(s)}</span>' for s in sources)
    return f'<div class="srcs"><span class="srcs-l">Sources</span>{chips}</div>'


def _user_html(text: str) -> str:
    safe = html.escape(text).replace("$", "&#36;").replace("\n", "<br>")
    return f'<div class="msg-user"><div class="bubble">{safe}</div></div>'


def _copy_button(text: str, align: str = "left"):
    """Petit bouton 'Copier' (copie `text` dans le presse-papiers)."""
    payload = json.dumps(text).replace("</", "<\\/")      # évite de fermer le <script>
    justify = "flex-end" if align == "right" else "flex-start"
    components.html(f"""
<style>
  body {{ margin:0; display:flex; justify-content:{justify}; font-family:sans-serif; }}
  button {{ display:flex; align-items:center; gap:6px; background:transparent; border:0;
            color:#6b7280; font-size:13px; padding:4px 8px; border-radius:6px; cursor:pointer; }}
  button:hover {{ background:rgba(128,128,128,.15); color:#374151; }}
</style>
<button id="b" title="Copier">
  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor"
       stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
    <rect x="9" y="9" width="13" height="13" rx="2"/>
    <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>
  </svg>
  <span id="l">Copier</span>
</button>
<script>
  const text = {payload};
  const btn = document.getElementById('b'), label = document.getElementById('l');
  function fallback() {{
    const t = document.createElement('textarea');
    t.value = text; document.body.appendChild(t); t.select();
    document.execCommand('copy'); t.remove();
  }}
  btn.onclick = async () => {{
    try {{ await navigator.clipboard.writeText(text); }} catch (e) {{ fallback(); }}
    label.textContent = 'Copié ✓';
    setTimeout(() => label.textContent = 'Copier', 1500);
  }};
</script>
""", height=34)


def _show(m: dict, i: int):
    if m["role"] == "user":
        st.markdown(_user_html(m["content"]), unsafe_allow_html=True)
        _copy_button(m["content"], align="right")      # copier ma question
        return
    with st.container(key=f"msg_ai_{i}"):
        st.markdown(m["content"])
        if m.get("sources"):
            st.markdown(_sources_html(m["sources"]), unsafe_allow_html=True)
        _copy_button(m["content"])                      # copier la réponse de PMA


def _sidebar(user: str, conv_id):
    with st.sidebar:
        st.markdown(f'<div class="pma-brand">{logo(30)}<span class="pma-display">PMA</span></div>'
                    f'<div class="pma-acct"><span class="pma-avatar">{html.escape(user[0].upper())}</span>'
                    f'<span class="pma-mail" title="{html.escape(user)}">{html.escape(user)}</span></div>',
                    unsafe_allow_html=True)
        st.button("Se déconnecter", key="logout", icon=":material/logout:",
                  on_click=_logout, use_container_width=True)
        st.button("Nouvelle conversation", key="newchat", icon=":material/add:", type="primary",
                  on_click=_new_chat, use_container_width=True)

        st.markdown('<p class="pma-side-label">Récents</p>', unsafe_allow_html=True)
        convs = history.list_conversations(user)
        if not convs:
            st.markdown('<p class="pma-side-empty">Tes conversations apparaîtront ici.</p>',
                        unsafe_allow_html=True)
        for c in convs:
            prefix = "convactive" if c["id"] == conv_id else "conv"
            col_title, col_del = st.columns([5, 1], vertical_alignment="center")
            col_title.button(c["title"], key=f"{prefix}_{c['id']}", on_click=_open,
                             args=(c["id"],), use_container_width=True)
            col_del.button("", key=f"del_{c['id']}", icon=":material/delete:",
                           help="Supprimer cette conversation",
                           on_click=_delete, args=(c["id"], user))


def _welcome(user: str):
    name = html.escape(st.session_state.get("user_name") or _first_name(user))
    st.markdown(f'<div class="pma-hello"><div class="pma-title">Bonjour {name}, '
                'sur quoi travailles-tu ?</div>'
                '<p>Pose ta question de gestion de projet. Pour les décisions importantes, '
                'vérifie la réponse avec ton superviseur.</p></div>', unsafe_allow_html=True)
    with st.container(key="suggest"):
        for row in (SUGGESTIONS[:2], SUGGESTIONS[2:]):
            cols = st.columns(2)
            for col, (icon, label, prompt) in zip(cols, row):
                col.button(f"{icon} {label}", key=f"sg_{label}", on_click=_ask,
                           args=(prompt,), use_container_width=True)


@st.fragment(run_every=1)
def _pending(conv_id: str):
    """Affiche l'attente + le bouton Arrêter, et surveille la fin de la génération."""
    if not jobs.is_running(conv_id):
        st.rerun()          # la réponse est enregistrée : on recharge la page pour l'afficher
    with st.container(key="msg_ai_live"):
        st.markdown("PMA réfléchit…")
        st.button("Arrêter la génération", key="stop", icon=":material/stop_circle:",
                  on_click=_stop, args=(conv_id,))


# ---------- Page ----------
def render_chat():
    inject_css("chat")
    user = st.session_state.user
    st.session_state.setdefault("conv_id", None)

    busy = jobs.is_running(st.session_state.conv_id)
    question = st.chat_input("Écris ta question sur ton projet…", disabled=busy)
    if not question:
        question = st.session_state.pop("pending", None)
    if question and not busy:
        if st.session_state.conv_id is None:
            st.session_state.conv_id = history.create_conversation(user, _title(question))
        history.add_message(st.session_state.conv_id, "user", question)
        jobs.start(st.session_state.conv_id, question)

    conv_id = st.session_state.conv_id
    _sidebar(user, conv_id)

    running = jobs.is_running(conv_id)       # avant de lire les messages (évite une course)
    messages = history.get_messages(conv_id, user) if conv_id else []
    if not messages:
        _welcome(user)
    for i, m in enumerate(messages):
        _show(m, i)

    if running:
        _pending(conv_id)
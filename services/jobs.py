"""Générations de réponses en arrière-plan.

Streamlit interrompt le script à chaque clic. Si la génération tournait dans le
script, la réponse était perdue quand l'utilisateur changeait de conversation.
Ici elle tourne dans un thread : elle se termine et s'enregistre dans la base
quoi qu'il arrive.
"""
import threading
from dataclasses import dataclass

from database import history
from services.llm import ask

STOPPED_MESSAGE = "Génération arrêtée."
ERROR_MESSAGE = "Je n’ai pas pu répondre pour le moment. Réessaie dans un instant."


@dataclass
class Job:
    question: str
    cancelled: bool = False


_jobs: dict[str, Job] = {}      # une génération au maximum par conversation
_lock = threading.Lock()


def is_running(conv_id) -> bool:
    with _lock:
        return conv_id in _jobs


def start(conv_id: str, question: str) -> bool:
    """Lance la génération en arrière-plan. Retourne False si une est déjà en cours."""
    with _lock:
        if conv_id in _jobs:
            return False
        job = Job(question)
        _jobs[conv_id] = job
    threading.Thread(target=_run, args=(conv_id, job), daemon=True).start()
    return True


def _run(conv_id: str, job: Job) -> None:
    try:
        res = ask(job.question)
        answer, sources = res["answer"], res.get("sources", [])
    except Exception as e:
        print(f"[PMA] Erreur de génération : {e}")      # détail dans le terminal
        answer, sources = ERROR_MESSAGE, []

    with _lock:
        if job.cancelled:            # arrêtée ou conversation supprimée : on jette le résultat
            return
        try:
            history.add_message(conv_id, "assistant", answer, sources)
        finally:
            _jobs.pop(conv_id, None)


def cancel(conv_id: str, notice: bool = True) -> None:
    """Arrête l'attente. notice=False : n'écrit rien (conversation supprimée)."""
    with _lock:
        job = _jobs.pop(conv_id, None)
        if job is None:
            return
        job.cancelled = True
        if notice:
            history.add_message(conv_id, "assistant", STOPPED_MESSAGE, [])
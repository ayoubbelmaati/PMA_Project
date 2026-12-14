"""Générations de réponses en arrière-plan, persistées dans l'historique Supabase."""
import threading
from dataclasses import dataclass
from services import history
from services.supabase_client import client_for_token
from services.llm import ask

STOPPED_MESSAGE = "Génération arrêtée."
ERROR_MESSAGE = "Je n’ai pas pu répondre pour le moment. Réessaie dans un instant."

@dataclass
class Job:
    question: str
    user_id: str
    access_token: str
    cancelled: bool = False

_jobs: dict[str, Job] = {}
_lock = threading.Lock()

def is_running(conv_id) -> bool:
    with _lock: return conv_id in _jobs

def start(conv_id: str, question: str, user_id: str, access_token: str) -> bool:
    with _lock:
        if conv_id in _jobs: return False
        job=Job(question,user_id,access_token)
        _jobs[conv_id]=job
    threading.Thread(target=_run,args=(conv_id,job),daemon=True).start()
    return True

def _run(conv_id: str, job: Job) -> None:
    try:
        res=ask(job.question)
        answer,sources=res["answer"],res.get("sources",[])
    except Exception as exc:
        print(f"[PMA] Erreur de génération : {exc}")
        answer,sources=ERROR_MESSAGE,[]
    with _lock:
        if job.cancelled: return
        try:
            client=client_for_token(job.access_token)
            history.add_message(client,conv_id,job.user_id,"assistant",answer,sources)
        except Exception as exc:
            print(f"[PMA] Impossible d'enregistrer la réponse : {exc}")
        finally:
            _jobs.pop(conv_id,None)

def cancel(conv_id: str, notice: bool = True) -> None:
    with _lock:
        job=_jobs.pop(conv_id,None)
        if job is not None: job.cancelled=True

"""
Connexion Gemini au système RAG de PMA_Project.
Gemini reçoit uniquement les extraits récupérés par rag.py.
"""

import os
import random
import time
from functools import lru_cache
from pathlib import Path

import httpx
from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

from services.rag import get_context


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

PROJECT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_DIR / ".env")

# Les valeurs du fichier .env sont prioritaires sur ces valeurs par défaut.
MODEL_NAME = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")
FALLBACK_MODEL = os.getenv("GEMINI_FALLBACK_MODEL", "gemini-3.6-flash")

# Erreurs temporaires : on réessaie. Les autres (400, 401, 403...) sont de vraies erreurs.
RETRYABLE_CODES = {429, 500, 503, 504}
MAX_ATTEMPTS = 2              # tentatives par modèle
BASE_DELAY = 2.0              # 2 s, puis 4 s...
REQUEST_TIMEOUT_MS = 60_000   # 60 s max par appel Gemini
MAX_OUTPUT_TOKENS = 8192      # plafond augmenté pour les réponses et plans détaillés

NO_INFO_MESSAGE = (
    "Je ne trouve pas suffisamment d'informations dans les documents "
    "disponibles pour répondre à cette question."
)

UNAVAILABLE_MESSAGE = (
    "Le service de génération est momentanément surchargé. "
    "Réessaie dans un instant."
)

SYSTEM_INSTRUCTION = f"""
Tu es un assistant spécialisé dans la méthodologie PM² et PM²-Agile.

Règles obligatoires :
1. Réponds en français, de manière claire, simple et structurée.
2. Utilise uniquement les informations présentes dans le contexte fourni.
3. N'invente aucune information et ne complète pas avec tes connaissances générales.
4. Si le contexte contient des informations partielles, réponds avec ce qu'il
   contient et précise ce qui manque. Si le contexte ne contient rien de
   pertinent, réponds uniquement :
   "{NO_INFO_MESSAGE}"
5. Explique les notions avec des exemples simples lorsque le contexte
   le permet.
6. Ne confonds pas les informations des documents.
7. Ne présente pas une hypothèse comme un fait.
8. Pour une question de fond, donne une réponse complète et détaillée, en visant 400 à 800 mots si le sujet le justifie. Pour une question simple, reste concis. Si une réponse longue ou un plan détaillé est demandé, développe les sections demandées sans limite de 250 mots, jusqu'à environ 1200 mots si nécessaire. Termine les phrases, tableaux et listes plutôt que de couper une partie en cours.
"""


class LLMUnavailableError(RuntimeError):
    """Gemini est indisponible (surcharge, quota, réseau) après tous les essais."""


# --------------------------------------------------
# CLIENT GEMINI
# --------------------------------------------------

@lru_cache(maxsize=1)
def get_client():
    """Crée le client Gemini une seule fois, avec un délai maximum par appel."""

    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        raise ValueError("GEMINI_API_KEY introuvable. Vérifie ton fichier .env.")

    return genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=REQUEST_TIMEOUT_MS),
    )


# --------------------------------------------------
# APPEL GEMINI AVEC RETRY + MODELE DE SECOURS
# --------------------------------------------------

def _call_model(model: str, prompt: str) -> str:
    """Un appel Gemini. Lève APIError ou une erreur réseau en cas d'échec."""

    response = get_client().models.generate_content(
        model=model,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            temperature=0.2,
            max_output_tokens=MAX_OUTPUT_TOKENS,
        ),
    )
    answer = (response.text or "").strip()

    # Détecte une réponse coupée par la limite de tokens
    candidates = response.candidates or []
    finish = str(candidates[0].finish_reason) if candidates else ""
    if "MAX_TOKENS" in finish:
        print(f"[{model}] réponse tronquée (MAX_TOKENS).")
        answer += "\n\n*(Réponse tronquée : pose une question plus précise pour obtenir la suite.)*"

    return answer


def _call_with_retry(model: str, prompt: str) -> str:
    """Relance l'appel en cas d'erreur temporaire, avec attente croissante."""

    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            return _call_model(model, prompt)

        except errors.APIError as e:
            if e.code not in RETRYABLE_CODES:
                raise                      # clé invalide, modèle introuvable...
            reason = f"erreur {e.code}"

        except (httpx.TimeoutException, httpx.TransportError) as e:
            reason = f"réseau ({type(e).__name__})"

        if attempt == MAX_ATTEMPTS:
            raise LLMUnavailableError(
                f"{model} indisponible après {MAX_ATTEMPTS} tentatives ({reason})."
            )

        delay = BASE_DELAY * (2 ** (attempt - 1)) + random.uniform(0, 1)
        print(f"[{model}] {reason}, nouvel essai dans {delay:.0f}s "
              f"({attempt}/{MAX_ATTEMPTS})...")
        time.sleep(delay)


# --------------------------------------------------
# GENERATION DE REPONSE
# --------------------------------------------------

def generate_answer(question: str, context: str) -> str:
    """Envoie la question et le contexte à Gemini (avec modèle de secours)."""

    if not question or not question.strip():
        raise ValueError("La question ne peut pas être vide.")

    if not context or not context.strip():
        return NO_INFO_MESSAGE

    prompt = f"""
CONTEXTE EXTRAIT DES DOCUMENTS PM² :
------------------------------------
{context}

QUESTION DE L'UTILISATEUR :
------------------------------------
{question}

Réponds à la question en respectant strictement les règles.
"""

    models = [MODEL_NAME]
    if FALLBACK_MODEL and FALLBACK_MODEL != MODEL_NAME:
        models.append(FALLBACK_MODEL)

    last_error = None
    for model in models:
        print(f"[Gemini] appel du modèle {model}...")
        try:
            answer = _call_with_retry(model, prompt)
        except LLMUnavailableError as e:
            last_error = e
            print(f"{e} Bascule sur le modèle suivant...")
            continue
        except errors.APIError as e:
            if e.code == 404:        # modèle inexistant : on passe au suivant
                last_error = e
                print(f"[{model}] modèle introuvable (404). Vérifie ton .env. "
                      "Bascule sur le modèle suivant...")
                continue
            raise                    # clé invalide, requête incorrecte...

        if not answer:
            raise RuntimeError("Gemini n'a retourné aucune réponse.")
        return answer

    raise LLMUnavailableError("Tous les modèles Gemini sont indisponibles.") from last_error


# --------------------------------------------------
# FONCTION PRINCIPALE : RAG + GEMINI
# --------------------------------------------------

def ask(
    question: str,
    top_k: int = 5,
    min_score: float = 0.35,
    source_type: str | None = None,
) -> dict:
    """
    Fonction principale appelée par jobs.py.

    Retourne :
    {
        "answer": réponse (ou message d'erreur lisible),
        "sources": liste des citations (vide si aucune réponse générée),
        "passages": passages bruts retrouvés par le RAG,
        "error": True si Gemini est indisponible
    }
    """

    print("[RAG] recherche des passages...")
    rag_result = get_context(
        question=question,
        k=top_k,
        min_score=min_score,
        source_type=source_type,
    )
    print(f"[RAG] {len(rag_result['results'])} passage(s) retenu(s).")

    if not rag_result["has_context"]:
        return {"answer": NO_INFO_MESSAGE, "sources": [], "passages": [], "error": False}

    try:
        answer = generate_answer(question, rag_result["context"])
    except LLMUnavailableError:
        # Pas de réponse générée : donc aucune source affichée.
        return {
            "answer": UNAVAILABLE_MESSAGE,
            "sources": [],
            "passages": rag_result["results"],
            "error": True,
        }

    # Le modèle a répondu « pas d'information » : pas de sources non plus.
    if answer.strip().startswith(NO_INFO_MESSAGE[:40]):
        return {"answer": answer, "sources": [], "passages": rag_result["results"], "error": False}

    return {
        "answer": answer,
        "sources": rag_result["sources"],
        "passages": rag_result["results"],
        "error": False,
    }


# --------------------------------------------------
# TEST EN LIGNE DE COMMANDE
# --------------------------------------------------

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Tester le système RAG + Gemini")
    parser.add_argument("--question", required=True, help="Question à poser à Gemini")
    parser.add_argument("--type", default=None, help="Filtrer par type de document")
    args = parser.parse_args()

    try:
        result = ask(question=args.question, source_type=args.type)

        print("\n" + "=" * 60)
        print("QUESTION :", args.question)
        print("=" * 60)

        print("\nRÉPONSE :\n")
        print(result["answer"])

        print("\nSOURCES :")
        for source in result["sources"]:
            print("-", source)

    except Exception as error:
        print(f"\nErreur : {error}")
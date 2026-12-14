
"""
RAG - Retrieval Augmented Generation.

Responsabilités :
- Transformer une question en embedding.
- Rechercher les passages dans ChromaDB.
- Filtrer les résultats selon leur pertinence.
- Préparer le contexte documentaire pour le LLM.
- Conserver les citations et les numéros de pages.

Ce module ne génère pas encore les réponses.
La génération sera ajoutée dans services/llm.py.
"""

from services import embeddings, vectorstore


# ---------- Configuration ----------

DEFAULT_TOP_K = 5

# Seuil initial à ajuster après les tests.
DEFAULT_MIN_SCORE = 0.35

# Taille maximale du contexte envoyé au LLM.
MAX_CONTEXT_CHARS = 12000


# ---------- 1. Recherche documentaire ----------

def retrieve(
    question: str,
    k: int = DEFAULT_TOP_K,
    min_score: float | None = DEFAULT_MIN_SCORE,
    source_type: str | None = None,
) -> list[dict]:
    """
    Recherche les passages les plus pertinents dans ChromaDB.

    Args:
        question: Question de l'utilisateur.
        k: Nombre maximum de passages à récupérer.
        min_score: Score minimum de pertinence (0 à 1).
        source_type: Filtre optionnel (openpm2, ece, projet...).

    Returns:
        Liste de passages contenant :
        text, score, source, page, title, citation...
    """

    if not isinstance(question, str) or not question.strip():
        raise ValueError("La question ne peut pas être vide.")

    if k < 1:
        raise ValueError("k doit être supérieur ou égal à 1.")

    if min_score is not None and not 0 <= min_score <= 1:
        raise ValueError("min_score doit être compris entre 0 et 1.")

    # 1. Vectorisation de la question
    query_embedding = embeddings.embed_query(question.strip())

    # 2. Recherche dans ChromaDB
    results = vectorstore.search(
        query_embedding=query_embedding,
        k=k,
        source_type=source_type,
    )

    # 3. Filtrage par pertinence
    if min_score is not None:
        results = [
            hit for hit in results
            if hit.get("score", 0) >= min_score
        ]

    return results


# ---------- 2. Préparation des sources ----------

def get_sources(results: list[dict]) -> list[str]:
    """
    Retourne les citations uniques des passages retrouvés.
    """

    sources = []
    seen = set()

    for hit in results:
        citation = hit.get("citation")

        if citation and citation not in seen:
            sources.append(citation)
            seen.add(citation)

    return sources


# ---------- 3. Construction du contexte ----------

def build_context(
    results: list[dict],
    max_chars: int = MAX_CONTEXT_CHARS,
) -> str:
    """
    Construit le contexte documentaire qui sera envoyé au LLM.

    Chaque passage conserve sa référence documentaire.
    """

    if max_chars < 1:
        raise ValueError("max_chars doit être supérieur à 0.")

    if not results:
        return ""

    passages = []
    current_size = 0

    for index, hit in enumerate(results, start=1):

        content = hit.get("text", "").strip()

        if not content:
            continue

        citation = hit.get("citation") or hit.get("source", "Source inconnue")

        score = hit.get("score", 0)

        passage = (
            f"[Extrait {index}]\n"
            f"Source : {citation}\n"
            f"Pertinence : {score:.2f}\n"
            f"Contenu :\n{content}"
        )

        separator = "\n\n"
        remaining = max_chars - current_size

        if len(passage) + len(separator) > remaining:

            # On ne tronque pas silencieusement un passage :
            # si le passage entier ne tient pas, on arrête.
            break

        passages.append(passage)
        current_size += len(passage) + len(separator)

    return "\n\n".join(passages)


# ---------- 4. Fonction principale du RAG ----------

def get_context(
    question: str,
    k: int = DEFAULT_TOP_K,
    min_score: float | None = DEFAULT_MIN_SCORE,
    source_type: str | None = None,
) -> dict:
    """
    Point d'entrée principal du module RAG.

    Retourne les résultats documentaires et le contexte
    nécessaires à la génération de la réponse par le LLM.
    """

    results = retrieve(
        question=question,
        k=k,
        min_score=min_score,
        source_type=source_type,
    )

    sources = get_sources(results)

    context = build_context(results)

    return {
        "question": question,
        "context": context,
        "results": results,
        "sources": sources,
        "has_context": bool(results),
    }


# ---------- 5. Test en ligne de commande ----------

if __name__ == "__main__":

    import argparse

    parser = argparse.ArgumentParser(
        description="Tester le moteur de recherche RAG de PMA."
    )

    parser.add_argument(
        "--search",
        required=True,
        help="Question à poser aux documents."
    )

    parser.add_argument(
        "--top-k",
        type=int,
        default=DEFAULT_TOP_K,
        help="Nombre de passages à récupérer."
    )

    parser.add_argument(
        "--threshold",
        type=float,
        default=DEFAULT_MIN_SCORE,
        help="Score minimum de pertinence."
    )

    parser.add_argument(
        "--type",
        default=None,
        help="Filtrer par type : openpm2, ece, projet..."
    )

    args = parser.parse_args()

    try:
        response = get_context(
            question=args.search,
            k=args.top_k,
            min_score=args.threshold,
            source_type=args.type,
        )

        print("\n" + "=" * 60)
        print("QUESTION :", response["question"])
        print("=" * 60)

        if not response["has_context"]:
            print("\nAucun passage suffisamment pertinent trouvé.")
        else:
            print(f"\n{len(response['results'])} passages retrouvés.")

            for i, hit in enumerate(response["results"], start=1):
                print(f"\n[{i}] Score : {hit['score']:.4f}")
                print(f"Source : {hit.get('citation', 'Inconnue')}")
                print("-" * 50)
                print(hit["text"][:500])

            print("\n" + "=" * 60)
            print("CONTEXTE DESTINÉ AU LLM")
            print("=" * 60)
            print(response["context"])

            print("\nSOURCES :")
            for source in response["sources"]:
                print("-", source)

    except Exception as error:
        print(f"\nErreur RAG : {error}")
        raise

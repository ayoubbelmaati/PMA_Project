"""Embeddings multilingues (français/anglais), 100 % locaux et gratuits."""
from functools import lru_cache

MODEL_NAME = "intfloat/multilingual-e5-small"


@lru_cache(maxsize=1)
def _model():
    from sentence_transformers import SentenceTransformer  # import tardif : chargé une seule fois
    return SentenceTransformer(MODEL_NAME)


def embed_passages(texts: list[str], batch_size: int = 32, show_progress: bool = False) -> list[list[float]]:
    """Vecteurs des blocs de documents (le modèle E5 attend le préfixe « passage: »)."""
    vecs = _model().encode([f"passage: {t}" for t in texts], batch_size=batch_size,
                           normalize_embeddings=True, show_progress_bar=show_progress)
    return vecs.tolist()


def embed_query(text: str) -> list[float]:
    """Vecteur d'une question (le modèle E5 attend le préfixe « query: »)."""
    return _model().encode(f"query: {text}", normalize_embeddings=True).tolist()

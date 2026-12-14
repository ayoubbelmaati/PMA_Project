"""Accès à la base vectorielle ChromaDB (stockée en local dans data/chroma)."""
from pathlib import Path

CHROMA_DIR = Path(__file__).resolve().parent.parent / "data" / "chroma"
COLLECTION = "pma_docs"


def get_collection(reset: bool = False):
    import chromadb
    from chromadb.config import Settings

    client = chromadb.PersistentClient(path=str(CHROMA_DIR),
                                       settings=Settings(anonymized_telemetry=False))
    if reset:
        try:
            client.delete_collection(COLLECTION)
        except Exception:
            pass
    return client.get_or_create_collection(COLLECTION, metadata={"hnsw:space": "cosine"})


def indexed_sources(col) -> dict:
    """{chemin_relatif: empreinte_du_fichier} pour tout ce qui est déjà indexé."""
    metas = col.get(include=["metadatas"])["metadatas"] or []
    return {m["source"]: m["file_hash"] for m in metas}


def delete_source(col, source: str) -> None:
    col.delete(where={"source": source})


def search(query_embedding: list[float], k: int = 5, source_type: str | None = None) -> list[dict]:
    """Retourne les k blocs les plus proches : {text, score (0-1), citation, source, page, ...}."""
    col = get_collection()
    total = col.count()
    if total == 0:
        return []
    res = col.query(query_embeddings=[query_embedding], n_results=min(k, total),
                    where={"source_type": source_type} if source_type else None,
                    include=["documents", "metadatas", "distances"])
    hits = []
    for text, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0]):
        hits.append({"text": text, "score": round(1 - dist, 4), **meta})
    return hits

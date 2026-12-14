"""Ingestion des documents : extraction -> découpage -> embeddings -> ChromaDB.

Usage (depuis le dossier PMA/, venv activé) :
    python -m services.ingest                      # indexe les nouveaux fichiers / met à jour
    python -m services.ingest --reset              # reconstruit tout l'index
    python -m services.ingest --search "Qu'est-ce qu'un jalon ?"        # teste la recherche
    python -m services.ingest --search "risques" --type ece             # filtre par type de source
"""
import argparse
import hashlib
import re
from pathlib import Path

DOCS_DIR = Path(__file__).resolve().parent.parent / "data" / "documents"
SUPPORTED = {".pdf", ".docx", ".pptx", ".txt", ".md"}

CHUNK_SIZE = 1000      # caractères par bloc (~250 tokens)
CHUNK_OVERLAP = 150    # chevauchement entre deux blocs
MIN_CHARS = 40         # ignore les pages quasi vides
BATCH = 128            # blocs envoyés à Chroma par lot

# Le premier sous-dossier de data/documents/ donne le type de source.
SOURCE_LABELS = {
    "ece": "Support ECE",
    "openpm2": "Open PM²",
    "projet": "Projet P2027-2",
    "general": "Document",
}


# ---------- 1. Extraction : chaque fonction renvoie [(numéro_de_page | None, texte)] ----------
def _extract_pdf(path: Path):
    try:
        import pymupdf4llm  # markdown propre (titres, tableaux)
        pages = pymupdf4llm.to_markdown(str(path), page_chunks=True)
        return [(i, p["text"]) for i, p in enumerate(pages, 1)]
    except ImportError:
        import fitz  # repli : texte brut
        with fitz.open(str(path)) as doc:
            return [(i, pg.get_text()) for i, pg in enumerate(doc, 1)]


def _extract_docx(path: Path):
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    doc = Document(str(path))
    blocks = []
    for child in doc.element.body.iterchildren():  # garde l'ordre paragraphes / tableaux
        if child.tag.endswith("}p"):
            para = Paragraph(child, doc)
            text = para.text.strip()
            if not text:
                continue
            style = (para.style.name if para.style is not None else "") or ""
            blocks.append(f"## {text}" if style.startswith(("Heading", "Titre")) else text)
        elif child.tag.endswith("}tbl"):
            rows = []
            for row in Table(child, doc).rows:
                cells = []
                for c in row.cells:
                    t = c.text.strip().replace("\n", " ")
                    if not cells or t != cells[-1]:  # cellules fusionnées = doublons
                        cells.append(t)
                if any(cells):
                    rows.append(" | ".join(cells))
            if rows:
                blocks.append("\n".join(rows))
    return [(None, "\n\n".join(blocks))]


def _extract_pptx(path: Path):
    from pptx import Presentation

    out = []
    for i, slide in enumerate(Presentation(str(path)).slides, 1):
        parts = []
        for shape in slide.shapes:
            if shape.has_text_frame and shape.text_frame.text.strip():
                parts.append(shape.text_frame.text.strip())
            if getattr(shape, "has_table", False) and shape.has_table:
                for row in shape.table.rows:
                    parts.append(" | ".join(c.text.strip() for c in row.cells))
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame is not None:
            notes = slide.notes_slide.notes_text_frame.text.strip()
            if notes:
                parts.append(notes)
        out.append((i, "\n\n".join(parts)))
    return out


def _extract_text(path: Path):
    return [(None, path.read_text(encoding="utf-8", errors="ignore"))]


EXTRACTORS = {".pdf": _extract_pdf, ".docx": _extract_docx, ".pptx": _extract_pptx,
              ".txt": _extract_text, ".md": _extract_text}


# ---------- 2. Découpage en blocs ----------
def _clean(text: str) -> str:
    text = text.replace("\r", "")
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _split_long(paragraph: str, size: int) -> list[str]:
    """Découpe un paragraphe trop long par phrases (puis par fenêtres si une phrase est géante)."""
    out, cur = [], ""
    for sentence in re.split(r"(?<=[.!?…])\s+", paragraph):
        while len(sentence) > size:
            if cur:
                out.append(cur)
                cur = ""
            out.append(sentence[:size])
            sentence = sentence[size:]
        if cur and len(cur) + 1 + len(sentence) > size:
            out.append(cur)
            cur = sentence
        else:
            cur = f"{cur} {sentence}" if cur else sentence
    if cur:
        out.append(cur)
    return out


def split_text(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """Regroupe les paragraphes en blocs d'environ `size` caractères, avec chevauchement."""
    units = []
    for para in (p.strip() for p in _clean(text).split("\n\n")):
        if para:
            units.extend(_split_long(para, size) if len(para) > size else [para])

    chunks, cur = [], ""
    for unit in units:
        if cur and len(cur) + 2 + len(unit) > size:
            chunks.append(cur)
            tail = cur[-overlap:]
            tail = tail[tail.find(" ") + 1:] if " " in tail else ""  # repart au début d'un mot
            cur = f"{tail}\n\n{unit}" if tail else unit
        else:
            cur = f"{cur}\n\n{unit}" if cur else unit
    if cur:
        chunks.append(cur)
    return chunks


# ---------- 3. Métadonnées ----------
def source_type_of(path: Path) -> str:
    parts = path.relative_to(DOCS_DIR).parts
    return parts[0].lower() if len(parts) > 1 else "general"


def make_citation(label: str, title: str, page, ext: str) -> str:
    where = "" if page is None else (f" – diapo {page}" if ext == ".pptx" else f" – p. {page}")
    return f"{label} – {title}{where}"


def file_hash(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def list_files() -> list[Path]:
    return sorted(p for p in DOCS_DIR.rglob("*")
                  if p.is_file() and p.suffix.lower() in SUPPORTED
                  and not p.name.startswith(("~$", ".")))


def build_chunks(path: Path, pages: list, fhash: str) -> list[dict]:
    rel = path.relative_to(DOCS_DIR).as_posix()
    stype = source_type_of(path)
    label = SOURCE_LABELS.get(stype, stype.capitalize())
    title = re.sub(r"[_\-]+", " ", path.stem).strip()
    ext = path.suffix.lower()

    chunks, n = [], 0
    for page, text in pages:
        if len(text.strip()) < MIN_CHARS:
            continue
        for piece in split_text(text):
            cid = hashlib.sha1(f"{rel}|{page}|{n}".encode()).hexdigest()
            chunks.append({
                "id": cid,
                "text": piece,
                "meta": {"source": rel, "source_type": stype, "title": title,
                         "page": page or 0, "chunk": n, "file_hash": fhash,
                         "citation": make_citation(label, title, page, ext)},
            })
            n += 1
    return chunks


# ---------- 4. Pipeline complet ----------
def ingest(reset: bool = False) -> None:
    from services import embeddings, vectorstore

    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    files = list_files()
    if not files:
        print(f"Aucun document trouvé dans {DOCS_DIR}")
        print("Ajoute tes PDF / DOCX / PPTX dans data/documents/ece/ ou data/documents/openpm2/.")
        return

    col = vectorstore.get_collection(reset=reset)
    indexed = {} if reset else vectorstore.indexed_sources(col)
    seen, stats = set(), {"nouveau": 0, "mis à jour": 0, "inchangé": 0, "supprimé": 0, "erreur": 0}

    for path in files:
        rel = path.relative_to(DOCS_DIR).as_posix()
        seen.add(rel)
        fhash = file_hash(path)
        if indexed.get(rel) == fhash:
            stats["inchangé"] += 1
            print(f"[inchangé]   {rel}")
            continue
        try:
            chunks = build_chunks(path, EXTRACTORS[path.suffix.lower()](path), fhash)
        except Exception as e:
            stats["erreur"] += 1
            print(f"[erreur]     {rel} : {e}")
            continue
        if not chunks:
            stats["erreur"] += 1
            print(f"[vide]       {rel} : aucun texte extrait (PDF scanné ? il faudrait un OCR)")
            continue

        if rel in indexed:
            vectorstore.delete_source(col, rel)
        for i in range(0, len(chunks), BATCH):
            part = chunks[i:i + BATCH]
            col.upsert(ids=[c["id"] for c in part],
                       embeddings=embeddings.embed_passages([c["text"] for c in part]),
                       documents=[c["text"] for c in part],
                       metadatas=[c["meta"] for c in part])
        stats["mis à jour" if rel in indexed else "nouveau"] += 1
        print(f"[{'mis à jour' if rel in indexed else 'nouveau'}]".ljust(13) + f"{rel} : {len(chunks)} blocs")

    for rel in set(indexed) - seen:  # fichiers supprimés du dossier
        vectorstore.delete_source(col, rel)
        stats["supprimé"] += 1
        print(f"[supprimé]   {rel}")

    print("\nRésumé : " + ", ".join(f"{v} {k}" for k, v in stats.items() if v))
    print(f"Total dans l'index : {col.count()} blocs")


def search_cli(query: str, k: int = 5, source_type: str | None = None) -> None:
    from services import embeddings, vectorstore

    hits = vectorstore.search(embeddings.embed_query(query), k=k, source_type=source_type)
    if not hits:
        print("Aucun résultat. Lance d'abord : python -m services.ingest")
        return
    for h in hits:
        preview = " ".join(h["text"].split())[:300]
        print(f"\n[{h['score']:.2f}] {h['citation']}  ({h['source_type']})\n{preview}…")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Indexe les documents de data/documents/ dans ChromaDB.")
    ap.add_argument("--reset", action="store_true", help="reconstruit tout l'index")
    ap.add_argument("--search", metavar="QUESTION", help="teste la recherche sur l'index")
    ap.add_argument("--type", metavar="TYPE", help="avec --search : filtre (ece, openpm2, projet...)")
    args = ap.parse_args()
    if args.search:
        search_cli(args.search, source_type=args.type)
    else:
        ingest(reset=args.reset)

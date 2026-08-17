import json
from pathlib import Path
import pypdf

from embed_to_chroma import index_chunks as index_chunks_chroma
from index_to_es import index_chunks as index_chunks_es

CHUNKS_DIR = Path("data/chunks")
CHUNKS_DIR.mkdir(parents=True, exist_ok=True)

CHUNK_SIZE = 300
CHUNK_OVERLAP = 50


def extract_text(pdf_path: str) -> str:
    reader = pypdf.PdfReader(pdf_path)
    pages_text = [page.extract_text() or "" for page in reader.pages]
    return "\n".join(pages_text)


def chunk_text(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    words = text.split()
    chunks = []
    start = 0
    while start < len(words):
        end = start + chunk_size
        chunks.append(" ".join(words[start:end]))
        start += chunk_size - overlap
    return chunks


def process_document(event: dict):
    filename = event["filename"]
    path = event["path"]

    print(f"[INGEST] Starting pipeline for: {filename}")

    text = extract_text(path)
    print(f"[INGEST] Extracted {len(text)} characters")

    chunk_texts = chunk_text(text)
    chunks = [{"chunk_id": i, "text": c} for i, c in enumerate(chunk_texts)]
    print(f"[INGEST] Split into {len(chunks)} chunks")

    output = {"filename": filename, "source_path": path, "chunks": chunks}
    out_path = CHUNKS_DIR / f"{Path(filename).stem}.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)
    print(f"[INGEST] Saved {len(chunks)} chunks to {out_path}")

    n_vector = index_chunks_chroma(filename, chunks)
    print(f"[INGEST] Embedded and indexed {n_vector} chunks into Chroma")

    n_es, es_errors = index_chunks_es(filename, chunks)
    print(f"[INGEST] Indexed {n_es} chunks into Elasticsearch")
    if es_errors:
        print(f"[INGEST] Elasticsearch errors: {es_errors[:2]}")

    print(f"[INGEST] Done processing: {filename}")
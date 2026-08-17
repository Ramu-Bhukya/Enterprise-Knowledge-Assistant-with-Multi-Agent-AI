import json
from pathlib import Path
import chromadb

CHUNKS_DIR = Path("data/chunks")
CHROMA_DIR = "data/chroma_db"

client = chromadb.PersistentClient(path=CHROMA_DIR)
collection = client.get_or_create_collection(name="enterprise-docs")


def index_chunks(filename: str, chunks: list[dict]):
    """Embed and upsert a single document's chunks into Chroma. Used for
    both the one-shot batch script and per-document ingestion on upload."""
    ids, documents, metadatas = [], [], []
    for chunk in chunks:
        ids.append(f"{filename}::{chunk['chunk_id']}")
        documents.append(chunk["text"])
        metadatas.append({"source_doc": filename, "chunk_index": chunk["chunk_id"]})

    collection.upsert(ids=ids, documents=documents, metadatas=metadatas)
    return len(documents)


def main():
    chunk_files = sorted(CHUNKS_DIR.glob("*.json"))
    print(f"Found {len(chunk_files)} chunked document(s)")

    total = 0
    for chunk_file in chunk_files:
        with open(chunk_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        total += index_chunks(data["filename"], data["chunks"])

    print(f"Embedding and storing {total} chunks...")
    print(f"Done. Collection now has {collection.count()} chunks total.")

    query = "shared security responsibility model"
    results = collection.query(query_texts=[query], n_results=3)

    print(f"\nQuery: '{query}'")
    for i, (doc, meta, dist) in enumerate(zip(
        results["documents"][0], results["metadatas"][0], results["distances"][0]
    )):
        print(f"\nResult {i+1} (distance={dist:.4f}, source={meta['source_doc']}, chunk={meta['chunk_index']}):")
        print(doc[:200] + "...")


if __name__ == "__main__":
    main()
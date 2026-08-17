import json
from pathlib import Path
from elasticsearch import Elasticsearch, helpers

CHUNKS_DIR = Path("data/chunks")
INDEX_NAME = "document-chunks"

es = Elasticsearch("http://localhost:9201", request_timeout=60)

INDEX_MAPPING = {
    "mappings": {
        "properties": {
            "source_doc": {"type": "keyword"},
            "chunk_index": {"type": "integer"},
            "text": {"type": "text"},
        }
    }
}


def ensure_index():
    if not es.indices.exists(index=INDEX_NAME):
        es.indices.create(index=INDEX_NAME, body=INDEX_MAPPING)


def index_chunks(filename: str, chunks: list[dict]):
    """Index a single document's chunks into Elasticsearch. Used for both
    the one-shot batch script and per-document ingestion on upload."""
    ensure_index()

    actions = [
        {
            "_index": INDEX_NAME,
            "_id": f"{filename}::{chunk['chunk_id']}",
            "_source": {
                "source_doc": filename,
                "chunk_index": chunk["chunk_id"],
                "text": chunk["text"],
            },
        }
        for chunk in chunks
    ]
    success, errors = helpers.bulk(es, actions, raise_on_error=False, request_timeout=60)
    es.indices.refresh(index=INDEX_NAME)
    return success, errors


def generate_actions():
    chunk_files = sorted(CHUNKS_DIR.glob("*.json"))
    for chunk_file in chunk_files:
        with open(chunk_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        for chunk in data["chunks"]:
            yield data["filename"], chunk


def main():
    ensure_index()

    total_success = 0
    for filename, chunk in generate_actions():
        pass  

    chunk_files = sorted(CHUNKS_DIR.glob("*.json"))
    for chunk_file in chunk_files:
        with open(chunk_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        success, errors = index_chunks(data["filename"], data["chunks"])
        total_success += success
        if errors:
            print(f"Errors for {data['filename']}: {len(errors)}")

    print(f"Indexed: {total_success} chunks")
    count = es.count(index=INDEX_NAME)["count"]
    print("Document count in index:", count)

    query = "shared responsibility"
    results = es.search(index=INDEX_NAME, query={"match": {"text": query}}, size=3)

    print(f"\nKeyword search: '{query}'")
    for hit in results["hits"]["hits"]:
        print(f"\nScore={hit['_score']:.3f}, source={hit['_source']['source_doc']}, chunk={hit['_source']['chunk_index']}")
        print(hit["_source"]["text"][:200] + "...")

if __name__ == "__main__":
    main()
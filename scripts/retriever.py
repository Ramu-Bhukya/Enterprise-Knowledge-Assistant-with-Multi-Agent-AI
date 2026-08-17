import chromadb
from elasticsearch import Elasticsearch

CHROMA_DIR = "data/chroma_db"
ES_INDEX = "document-chunks"

chroma_client = chromadb.PersistentClient(path=CHROMA_DIR)
collection = chroma_client.get_or_create_collection(name="enterprise-docs")

es = Elasticsearch("http://localhost:9201", request_timeout=60)


def retrieve(query: str, n: int = 5) -> list[dict]:
    """Queries both the vector DB (semantic) and Elasticsearch (keyword),
    merges results using reciprocal rank fusion, and returns a deduplicated,
    ranked list of chunks."""

    # --- Semantic search ---
    vector_results = collection.query(query_texts=[query], n_results=n)
    vector_hits = []
    for doc, meta in zip(vector_results["documents"][0], vector_results["metadatas"][0]):
        key = f"{meta['source_doc']}::{meta['chunk_index']}"
        vector_hits.append((key, doc, meta))

    # --- Keyword search ---
    es_results = es.search(index=ES_INDEX, query={"match": {"text": query}}, size=n)
    keyword_hits = []
    for hit in es_results["hits"]["hits"]:
        src = hit["_source"]
        key = f"{src['source_doc']}::{src['chunk_index']}"
        keyword_hits.append((key, src["text"], {"source_doc": src["source_doc"], "chunk_index": src["chunk_index"]}))

    # --- Reciprocal rank fusion: combine both ranked lists into one score per chunk ---
    K = 60  # standard RRF constant, dampens the impact of rank 1 vs rank 2 etc.
    scores: dict[str, float] = {}
    chunk_data: dict[str, dict] = {}

    for rank, (key, text, meta) in enumerate(vector_hits):
        scores[key] = scores.get(key, 0) + 1 / (K + rank + 1)
        chunk_data[key] = {"text": text, "meta": meta, "from_vector": True, "from_keyword": False}

    for rank, (key, text, meta) in enumerate(keyword_hits):
        scores[key] = scores.get(key, 0) + 1 / (K + rank + 1)
        if key in chunk_data:
            chunk_data[key]["from_keyword"] = True
        else:
            chunk_data[key] = {"text": text, "meta": meta, "from_vector": False, "from_keyword": True}

    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)

    results = []
    for key, score in ranked[:n]:
        entry = chunk_data[key]
        results.append({
            "chunk_key": key,
            "score": round(score, 5),
            "source_doc": entry["meta"]["source_doc"],
            "chunk_index": entry["meta"]["chunk_index"],
            "text": entry["text"],
            "from_vector": entry["from_vector"],
            "from_keyword": entry["from_keyword"],
        })

    return results


if __name__ == "__main__":
    sample_queries = [
        "shared responsibility model",
        "data encryption at rest",
        "compliance certifications",
        "AWS Trusted Advisor",
    ]

    for query in sample_queries:
        print(f"\n{'='*70}\nQuery: {query}\n{'='*70}")
        results = retrieve(query, n=3)
        for r in results:
            sources = []
            if r["from_vector"]:
                sources.append("vector")
            if r["from_keyword"]:
                sources.append("keyword")
            print(f"\n[score={r['score']}] chunk={r['chunk_index']} via={'+'.join(sources)}")
            print(r["text"][:180] + "...")
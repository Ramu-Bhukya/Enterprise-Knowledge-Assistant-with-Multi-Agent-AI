import chromadb
from elasticsearch import Elasticsearch
from retriever import retrieve

CHROMA_DIR = "data/chroma_db"
ES_INDEX = "document-chunks"

chroma_client = chromadb.PersistentClient(path=CHROMA_DIR)
collection = chroma_client.get_or_create_collection(name="enterprise-docs")
es = Elasticsearch("http://localhost:9201", request_timeout=60)


def vector_only(query: str, n: int = 3) -> list[dict]:
    results = collection.query(query_texts=[query], n_results=n)
    return [
        {"chunk_index": meta["chunk_index"], "text": doc}
        for doc, meta in zip(results["documents"][0], results["metadatas"][0])
    ]


def keyword_only(query: str, n: int = 3) -> list[dict]:
    results = es.search(index=ES_INDEX, query={"match": {"text": query}}, size=n)
    return [
        {"chunk_index": hit["_source"]["chunk_index"], "text": hit["_source"]["text"]}
        for hit in results["hits"]["hits"]
    ]


def hybrid(query: str, n: int = 3) -> list[dict]:
    results = retrieve(query, n=n)
    return [{"chunk_index": r["chunk_index"], "text": r["text"]} for r in results]


def summarize(results: list[dict]) -> str:
    return ", ".join(f"chunk {r['chunk_index']}" for r in results) if results else "(no results)"


# Queries deliberately chosen to stress each retrieval method differently:
# - a paraphrase (no shared keywords) should favor vector search
# - an exact-term/acronym lookup should favor keyword search
# - hybrid should do at least as well as the better of the two on every query
TEST_QUERIES = [
    {
        "query": "how does AWS keep unauthorized people out of customer accounts",
        "note": "paraphrase, no literal keyword overlap with the source text -> tests semantic search",
    },
    {
        "query": "GuardDuty",
        "note": "exact product name, single token -> tests keyword search",
    },
    {
        "query": "15-minute response time",
        "note": "exact phrase from the document -> both methods should find it, sanity check",
    },
    {
        "query": "protecting data confidentiality and integrity",
        "note": "conceptual phrasing close to but not identical to source wording",
    },
]


def main():
    for case in TEST_QUERIES:
        query = case["query"]
        print(f"\n{'='*80}\nQuery: {query}\nWhy: {case['note']}\n{'='*80}")

        v = vector_only(query)
        k = keyword_only(query)
        h = hybrid(query)

        print(f"Vector-only:  {summarize(v)}")
        print(f"Keyword-only: {summarize(k)}")
        print(f"Hybrid:       {summarize(h)}")

        v_chunks = {r["chunk_index"] for r in v}
        k_chunks = {r["chunk_index"] for r in k}
        h_chunks = {r["chunk_index"] for r in h}

        only_in_vector = v_chunks - k_chunks
        only_in_keyword = k_chunks - v_chunks
        hybrid_caught_both = (only_in_vector & h_chunks) or (only_in_keyword & h_chunks)

        if only_in_vector:
            print(f"  -> Vector found chunk(s) {only_in_vector} that keyword search missed")
        if only_in_keyword:
            print(f"  -> Keyword found chunk(s) {only_in_keyword} that vector search missed")
        if hybrid_caught_both:
            print("  -> Hybrid successfully combined findings from both methods")


if __name__ == "__main__":
    main()
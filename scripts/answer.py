from dotenv import load_dotenv
load_dotenv()

import os
from anthropic import Anthropic
from retriever import retrieve

client = Anthropic()

MODEL = "claude-sonnet-5"

SYSTEM_PROMPT = """You are an assistant that answers questions using ONLY the provided context chunks.
Rules:
- Only use information present in the context below. Do not use outside knowledge.
- If the context doesn't contain the answer, say so clearly instead of guessing.
- Cite which chunk(s) you used for each part of your answer, using the format [chunk N].
"""


def extract_text(response) -> str:
    for block in response.content:
        if block.type == "text":
            return block.text
    return ""


def build_context_block(chunks: list[dict]) -> str:
    parts = []
    for c in chunks:
        parts.append(f"[chunk {c['chunk_index']}] (source: {c['source_doc']})\n{c['text']}")
    return "\n\n".join(parts)


def answer_query(query: str, n: int = 5) -> dict:
    chunks = retrieve(query, n=n)
    context = build_context_block(chunks)

    user_prompt = f"""Context:
{context}

Question: {query}

Answer the question using only the context above, citing chunk numbers."""

    response = client.messages.create(
        model=MODEL,
        max_tokens=500,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_prompt}],
    )

    answer_text = extract_text(response)

    return {
        "query": query,
        "answer": answer_text,
        "chunks_used": [c["chunk_index"] for c in chunks],
        "sources": list({c["source_doc"] for c in chunks}),
    }


if __name__ == "__main__":
    sample_questions = [
        "What is the AWS shared responsibility model?",
        "What compliance certifications does AWS have?",
        "How fast does AWS Enterprise Support respond?",
    ]

    for q in sample_questions:
        print(f"\n{'='*70}\nQ: {q}\n{'='*70}")
        result = answer_query(q)
        print(result["answer"])
        print(f"\n(chunks retrieved: {result['chunks_used']})")
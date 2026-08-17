from dotenv import load_dotenv
load_dotenv()

from typing import TypedDict
from langgraph.graph import StateGraph, END
from anthropic import Anthropic
from retriever import retrieve
from answer import answer_query

client = Anthropic()
MODEL = "claude-sonnet-5"


class AgentState(TypedDict):
    query: str
    route: str
    answer: str
    chunks_used: list


ROUTER_SYSTEM_PROMPT = """You are a query router for a document Q&A system.
Classify the user's query into exactly one category:

- "simple": a single, direct factual question answerable by retrieving one piece of context and answering it.
- "multi_step": a question that requires connecting multiple pieces of information, comparing things,
  or reasoning across more than one fact before an answer can be given.

Respond with ONLY the word "simple" or "multi_step", nothing else."""


def extract_text(response) -> str:
    for block in response.content:
        if block.type == "text":
            return block.text
    return ""


def router_node(state: AgentState) -> AgentState:
    response = client.messages.create(
        model=MODEL,
        max_tokens=10,
        system=ROUTER_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": state["query"]}],
    )
    label = extract_text(response).strip().lower()
    state["route"] = label if label in ("simple", "multi_step") else "simple"
    return state


def simple_qa_node(state: AgentState) -> AgentState:
    result = answer_query(state["query"])
    state["answer"] = result["answer"]
    state["chunks_used"] = result["chunks_used"]
    return state


def multi_step_node(state: AgentState) -> AgentState:
    decompose_prompt = f"""Break this question into 2-3 simpler sub-questions that together would answer it.
Return only the sub-questions, one per line, no numbering.

Question: {state['query']}"""

    response = client.messages.create(
        model=MODEL,
        max_tokens=200,
        messages=[{"role": "user", "content": decompose_prompt}],
    )
    sub_questions = [q.strip() for q in extract_text(response).strip().split("\n") if q.strip()]

    all_chunks = []
    sub_answers = []
    for sub_q in sub_questions:
        result = answer_query(sub_q)
        sub_answers.append(f"Sub-question: {sub_q}\nAnswer: {result['answer']}")
        all_chunks.extend(result["chunks_used"])

    synthesis_prompt = f"""Original question: {state['query']}

Here are answers to sub-questions that together should answer it:

{chr(10).join(sub_answers)}

Now write one combined, coherent answer to the original question, synthesizing the above."""

    final = client.messages.create(
        model=MODEL,
        max_tokens=2000,
        messages=[{"role": "user", "content": synthesis_prompt}],
    )

    state["answer"] = extract_text(final)
    state["chunks_used"] = list(set(all_chunks))
    return state


def route_decision(state: AgentState) -> str:
    return state["route"]


graph = StateGraph(AgentState)
graph.add_node("router", router_node)
graph.add_node("simple_qa", simple_qa_node)
graph.add_node("multi_step", multi_step_node)

graph.set_entry_point("router")
graph.add_conditional_edges("router", route_decision, {
    "simple": "simple_qa",
    "multi_step": "multi_step",
})
graph.add_edge("simple_qa", END)
graph.add_edge("multi_step", END)

app = graph.compile()


def run_query(query: str) -> dict:
    result = app.invoke({"query": query, "route": "", "answer": "", "chunks_used": []})
    return result


if __name__ == "__main__":
    test_queries = [
        "How fast does AWS Enterprise Support respond?",
        "What compliance certifications does AWS have, and how does that relate to their shared responsibility model?",
    ]

    for query in test_queries:
        print(f"\n{'='*70}\nQuery: {query}\n{'='*70}")
        result = run_query(query)
        print(f"Routed as: {result['route']}")
        print(f"Answer: {result['answer']}")
        print(f"\n(chunks used: {result['chunks_used']})")
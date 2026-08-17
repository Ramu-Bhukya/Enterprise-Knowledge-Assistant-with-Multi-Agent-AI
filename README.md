# Enterprise-Knowledge-Assistant-with-Multi-Agent-AI

## Why I built this

Most RAG tutorials treat document ingestion as something you do once, upfront, before the real work starts. You load a folder of files, chunk them, embed them, and then spend the rest of the tutorial on the agent logic. That's not how knowledge actually moves through a real organization. New documents show up constantly, policies get updated, reports get filed, and a system that only understands documents from one static batch is already out of date the moment someone uploads something new.

I wanted to build something that treats document ingestion as a live pipeline rather than a one-time setup step. So this project streams new documents in through Kafka, processes them through a real ETL pipeline, indexes them for both semantic and keyword search, and answers questions through a small team of agents that decide how to handle each query rather than treating every question the same way.

## The architecture

**Kafka producer and consumer.** When a new document arrives, an event gets published to a document-events topic with its filename, path, and size. A consumer listens continuously and kicks off the ingestion pipeline the moment a new event shows up, rather than processing on a fixed schedule.

**Text extraction and chunking.** Each PDF gets its raw text pulled out and split into overlapping chunks, 300 words per chunk with a 50-word overlap, so a fact sitting near a chunk boundary doesn't get sliced in half and lose its meaning.

**Vector store and Elasticsearch.** Every chunk gets embedded and stored in Chroma for semantic search, and the same chunk's raw text also gets indexed into Elasticsearch for keyword search. Neither one replaces the other; they're kept as two separate retrieval paths.

**The Retriever Agent.** A single query gets sent to both Chroma and Elasticsearch at once, and the two ranked result lists get merged using reciprocal rank fusion. This technique combines rankings from different search methods without needing to compare incompatible scoring scales directly.

**The Answering Agent.** Takes the merged context and the original question and asks an LLM to answer using only what's in that context, citing which chunks it used. If the context doesn't actually contain the answer, it says so instead of guessing.

**The Router/Orchestrator Agent.** Before any of that happens, a lightweight classification step decides whether a question is simple enough to go straight to the Retriever and Answerer, or complex enough that it needs to be broken into sub-questions first, answered individually, and then synthesized into one combined answer.

**All of it is chained together with LangGraph**, a small state machine where the router decides which path a query takes, and both paths converge back into a single answer.

**FastAPI and React on top.** A `/upload` endpoint accepts a new PDF, saves it, publishes it to Kafka, and runs it through the full ingestion pipeline. Hence, a document uploaded through the browser is searchable within seconds. A `/ask` endpoint runs a question through the full agent chain. The React frontend is just those two things wired to a page: an upload button and a question box.

## What actually went wrong

The retriever, when I first tested it against vector-only and keyword-only search separately, proved its own value in a very literal way. A query for the exact product name "GuardDuty" only returned one chunk from keyword search, since that's the only chunk containing that literal word, while semantic search pulled in two more chunks about the same monitoring topic that didn't happen to use that exact term. Hybrid kept all three. That's not a hypothetical benefit; that's the actual difference in results.

A subtler bug came from how Claude's response content is structured. When the model uses extended thinking, the first block in its response can be a ThinkingBlock rather than the text answer itself, so grabbing `response.content[0].text` directly failed with an attribute error every time that happened. The fix was to loop through the content blocks and pick out the one that's actually text, rather than assuming position zero is always the answer.

The multi-step answering path kept getting cut off mid-sentence the first two times I tested it, because synthesizing several sub-answers into one coherent response needs more room than a single direct answer does, and the token limit I'd set was sized for the simpler case, not the compound one.

Wiring the FastAPI backend to the existing scripts also broke in a way that's easy to miss: `ingest.py` imported its neighboring scripts using bare module names, which only resolves correctly when the scripts folder itself is on Python's import path, but `app.py` imported it as `scripts.ingest`, a package-style import that puts the project root on the path instead, two different import conventions are clashing with each other. The fix was to make `app.py` explicitly add the `scripts` folder to its own import path, matching the convention the existing scripts already used, rather than restructuring everything into a formal package.

## What convinced me it actually works

The clearest proof came after the frontend was done, when I asked a question the uploaded document genuinely couldn't answer: when did the USA gain independence, against a Constitution excerpt that doesn't cover the Revolutionary War. The system said plainly that it couldn't answer based on the given context, rather than reaching into general knowledge and producing something confident-sounding and wrong. A system that admits what it doesn't know is more trustworthy than one that always has an answer, and that refusal was better evidence of grounding than any of the correct answers were.

I also uploaded three completely unrelated documents over the course of testing: an AWS security whitepaper, a paper on the philosophy of computer science, and an excerpt of the U.S. Constitution, and the system handled all three without a single code change. Nothing in the pipeline has any special-case logic for any of them. It only knows what's actually been ingested.

## What this project actually demonstrates

Building the ingestion side as a live, event-driven pipeline rather than a one-time load is what separates this from a typical RAG demo. The retriever, answerer, and router aren't just glued together; each one has an independent, falsifiable test behind it: does hybrid retrieval actually outperform either method alone, does the answering agent actually refuse to hallucinate, does the router actually send different queries down different paths. Proving each piece independently before chaining them together is what makes the final system something I can trust, not just something that happens to produce convincing-looking output.

## Test Connection: Kafka, Elastcisearch

- `uv run python scripts\test_connections.py`

## Simulate Producer and Consumer

- Terminal 1: `uv run python scripts\producer.py`

  ![producer.png](/screenshots/producer.png)

- Terminal 2: `uv run python scripts\consumer_test.py`

  ![consumer.png](/screenshots/consumer.png)

## Pdf text extraction check

- `uv run python scripts\check_pdf.py`

  ![check_pdf.png](/screenshots/check_pdf.png)

## Consumer Ingestion Test 

- Terminal 1: `uv run python scripts\consumer_ingest.py`

    ![consumeringestion_test.png](/screenshots/consumeringestion_test.png)

- Terminal 2: `uv run python scripts\producer.py`

## Chroma's embedding function

- `uv run python scripts\embed_to_chroma.py`

    ![embedtochroma.png](/screenshots/embedtochroma.png)

## Index Raw Text in Elasticsearch

- `uv run python scripts\index_to_es.py`

    ![indextoes.png](/screenshots/indextoes.png)

## The Retriever Agent

- `uv run python scripts\retriever.py`

    ![samplequery.png](/screenshots/samplequery.png)

## The Answering Agent 

- `uv run python scripts\answer.py`

    ![answeringagent.png](/screenshots/answeringagent.png)

## Orchestrator Agent

- `uv run python scripts\agent_graph.py`

    ![orchestratoragent.png](/screenshots/orchestratoragent.png)

## Test & Validate Retrieval Quality

- `uv run python scripts\evaluate_retrieval.py`

    ![test&validateretrievalquality.png](/screenshots/testvalidateretrievalquality.png)

## API (FastAPI)

- `uv run uvicorn app:app --reload --port 8001`

    ![openapidocs.png](/screenshots/openapidocs.png)

    ### http://localhost:8001/upload

    	
    Response body: 200

    {
    "status": "ingested",
    "filename": "s44279-026-00510-w.pdf",
    "message": "Document processed and indexed. It's now searchable."
    }

    ![upload_api_test.png](/screenshots/upload_api_test.png)

    ### http://localhost:8001/ask

    {
    "query": "Tell me more about computer science",
    "route": "simple",
    "answer": "# Computer Science: An Overview\n\nBased on the provided context, computer science is a multifaceted discipline with a complex history and evolving identity.\n\n## Definitions and Early Conceptions\n\nComputer science lacked a standard definition for much of its early history, with several competing conceptualizations emerging [chunk 5]:\n- **(D1)** \"the study of computer-related phenomena\"\n- **(D2)** \"the study of algorithms\"\n- **(D3)** \"the study of the structure of information\"\n- **(D4)** \"the study and management of complexity\"\n\nAt the time these definitions emerged, computer science had no standard consensus on **what**, **how**, or **to what level** it should be taught, and it also had to consider the relevance of other fields such as the social sciences [chunk 5].\n\n## Relationship to Other Sciences\n\nComputer science has deep interdisciplinary roots:\n- It has ties to natural sciences and mathematics, though related technology plays a more significant role [chunk 5].\n- In the sense of physics and biology, computer science functions as an **experimental science** [chunk 9], though there have historically been proposals to refine computer science by expressing its axioms similarly to physics [chunk 8].\n- Mathematics has been seen as fundamental to building models for computer science study, and logic strengthens both computer science broadly and programming specifically—though this has led to complex problems like **P = NP** [chunk 8].\n- Experimental research within computer science itself has historically been considered \"inadequate,\" as illustrated by China's development of computer science from 1956–1985, which required techn",
    "chunks_used": [
        5,
        9,
        8,
        30,
        31
    ]
    }

    ![ask.png](/screenshots/ask.png)

## React Frontend

- `npm install`: `npm run dev`

    http://localhost:5173

    1. Test 1: Out of context

    ![test_out_of_context.png](/screenshots/test_out_of_context.png)

    2. Test 2: Within context 

    ![withincontext.png](/screenshots/withincontext.png)

    ![withincontext2.png](/screenshots/withincontext2.png)

import json
import sys
import time
from pathlib import Path

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from kafka import KafkaProducer

sys.path.append(str(Path(__file__).parent / "scripts"))

from ingest import process_document
from agent_graph import run_query

DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)

TOPIC = "document-events"

app = FastAPI(title="Enterprise Knowledge Assistant API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

producer = KafkaProducer(
    bootstrap_servers="localhost:9093",
    value_serializer=lambda v: json.dumps(v).encode("utf-8"),
)


class AskRequest(BaseModel):
    query: str


@app.get("/")
def root():
    return {"status": "ok", "message": "Enterprise Knowledge Assistant API"}


@app.post("/upload")
async def upload_document(file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported")

    dest_path = DATA_DIR / file.filename
    contents = await file.read()
    with open(dest_path, "wb") as f:
        f.write(contents)

    event = {
        "filename": file.filename,
        "path": str(dest_path),
        "size_bytes": len(contents),
        "event_type": "new_document",
        "timestamp": time.time(),
    }

    producer.send(TOPIC, value=event)
    producer.flush()

    try:
        process_document(event)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ingestion failed: {e}")

    return {
        "status": "ingested",
        "filename": file.filename,
        "message": "Document processed and indexed. It's now searchable.",
    }


@app.post("/ask")
def ask(request: AskRequest):
    result = run_query(request.query)
    return {
        "query": request.query,
        "route": result["route"],
        "answer": result["answer"],
        "chunks_used": result["chunks_used"],
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
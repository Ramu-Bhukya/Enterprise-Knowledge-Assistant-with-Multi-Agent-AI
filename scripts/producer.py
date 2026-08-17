import json
import time
from pathlib import Path
from kafka import KafkaProducer

DATA_DIR = Path("data")
TOPIC = "document-events"

producer = KafkaProducer(
    bootstrap_servers="localhost:9093",
    value_serializer=lambda v: json.dumps(v).encode("utf-8"),
)

def build_event(pdf_path: Path) -> dict:
    stat = pdf_path.stat()
    return {
        "filename": pdf_path.name,
        "path": str(pdf_path),
        "size_bytes": stat.st_size,
        "event_type": "new_document",
        "timestamp": time.time(),
    }

def main():
    pdf_files = sorted(DATA_DIR.glob("*.pdf"))
    print(f"Found {len(pdf_files)} document(s) to stream:")
    for f in pdf_files:
        print(f" - {f.name}")

    for pdf_path in pdf_files:
        event = build_event(pdf_path)
        producer.send(TOPIC, value=event)
        print(f"Sent event for: {event['filename']}")
        time.sleep(1)

    producer.flush()
    print("Done.")

if __name__ == "__main__":
    main()
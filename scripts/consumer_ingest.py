import json
from kafka import KafkaConsumer
from ingest import process_document

consumer = KafkaConsumer(
    "document-events",
    bootstrap_servers="localhost:9093",
    value_deserializer=lambda v: json.loads(v.decode("utf-8")),
    auto_offset_reset="latest", 
    group_id="ingestion-service",
)

print("Listening for new document events... (Ctrl+C to stop)")

for msg in consumer:
    event = msg.value
    print(f"\nReceived event: {event}")
    process_document(event)
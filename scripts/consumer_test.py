import json
from kafka import KafkaConsumer

consumer = KafkaConsumer(
    "document-events",
    bootstrap_servers="localhost:9093",
    value_deserializer=lambda v: json.loads(v.decode("utf-8")),
    auto_offset_reset="earliest",
    consumer_timeout_ms=10000,
)

count = 0
for msg in consumer:
    count += 1
    print(msg.value)

print(f"Total messages consumed: {count}")
from kafka import KafkaProducer
from elasticsearch import Elasticsearch

producer = KafkaProducer(bootstrap_servers="localhost:9093")
print("Kafka connected")

es = Elasticsearch("http://localhost:9201", request_timeout=60)
print("Elasticsearch connected:", es.info()["version"]["number"])
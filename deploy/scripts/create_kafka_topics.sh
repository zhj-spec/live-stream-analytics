#!/bin/bash
# Create all Kafka topics for the live-streaming analytics system.
# Run on hadoop01 (or wherever Kafka broker is accessible).
# Usage: bash create_kafka_topics.sh [bootstrap_server]

BOOTSTRAP_SERVER="${1:-localhost:9092}"
KAFKA_BIN="${KAFKA_HOME:-/opt/kafka}/bin"

echo "Creating Kafka topics on $BOOTSTRAP_SERVER ..."

# Topic definitions: name:partitions:replication_factor
TOPICS=(
  "live_raw_events:6:2"
  "live_viewer_metrics:3:2"
  "live_sales_metrics:3:2"
  "live_sentiment_metrics:3:2"
  "live_hot_products:2:2"
  "live_anomaly_alerts:1:3"
)

for entry in "${TOPICS[@]}"; do
  IFS=':' read -r name partitions rf <<< "$entry"
  echo "  Creating topic: $name (partitions=$partitions, rf=$rf)"

  ${KAFKA_BIN}/kafka-topics.sh \
    --bootstrap-server "$BOOTSTRAP_SERVER" \
    --create \
    --topic "$name" \
    --partitions "$partitions" \
    --replication-factor "$rf" \
    --if-not-exists \
    --config compression.type=snappy \
    --config retention.ms=604800000 2>/dev/null || true
done

echo "Topic creation complete. Listing topics:"
${KAFKA_BIN}/kafka-topics.sh --bootstrap-server "$BOOTSTRAP_SERVER" --list

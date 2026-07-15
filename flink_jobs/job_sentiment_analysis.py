"""Flink Job 3: Sentiment Analysis - Comment sentiment scoring.

Uses jieba tokenizer + keyword dictionaries for Chinese text sentiment.
Outputs: positive/negative/neutral ratios, sentiment_score, top keywords per room.

Sinks to: Redis, Kafka 'live_sentiment_metrics'
"""

import json
import logging
from datetime import datetime, timezone

from pyflink.datastream import StreamExecutionEnvironment
from pyflink.datastream.connectors.kafka import KafkaSource, KafkaSink, KafkaOffsetsInitializer
from pyflink.datastream.formats.json import JsonRowDeserializationSchema, JsonRowSerializationSchema
from pyflink.common import WatermarkStrategy, Types, Time
from pyflink.datastream.window import SlidingEventTimeWindows
from pyflink.datastream.functions import (
    AggregateFunction, MapFunction, RichMapFunction,
)

from flink_jobs.common.config import FlinkJobConfig

logger = logging.getLogger("flink.sentiment")

# Positive and negative keyword dictionaries (simplified)
POSITIVE_KEYWORDS = {
    "好", "棒", "赞", "喜欢", "推荐", "划算", "超值", "漂亮", "好用", "好评",
    "种草", "回购", "便宜", "质量好", "支持", "良心", "不错", "值得", "完美",
    "爱了", "绝了", "冲", "秒杀", "买它", "实惠", "正品", "好看", "舒服",
    "高级", "精致", "性价比", "无敌", "惊喜", "满意",
}

NEGATIVE_KEYWORDS = {
    "差", "烂", "垃圾", "坑", "骗", "贵", "假货", "不好", "失望", "差评",
    "退货", "质量差", "不值", "别买", "垃圾货", "坑人", "上当", "后悔",
    "差劲", "无语", "太贵", "瑕疵", "损坏", "劣质", "不值钱",
}


def analyze_sentiment(text: str) -> tuple[str, float]:
    """Simple dictionary-based sentiment analysis.

    Returns:
        Tuple of (sentiment_label, score) where score is -1.0 to 1.0.
    """
    if not text:
        return "neutral", 0.0

    # Try jieba if available, otherwise use simple substring matching
    try:
        import jieba
        words = set(jieba.lcut(text))
    except ImportError:
        words = set(text)

    pos_count = sum(1 for w in words if w in POSITIVE_KEYWORDS)
    neg_count = sum(1 for w in words if w in NEGATIVE_KEYWORDS)

    total = pos_count + neg_count
    if total == 0:
        return "neutral", 0.0

    score = (pos_count - neg_count) / total

    if score > 0.3:
        return "positive", score
    elif score < -0.3:
        return "negative", score
    return "neutral", score


class SentimentAccumulator:
    def __init__(self):
        self.positive = 0
        self.negative = 0
        self.neutral = 0
        self.scores = []  # All sentiment scores for averaging


class SentimentAggregator(AggregateFunction):
    """Aggregate comment sentiments within a sliding window."""

    def create_accumulator(self):
        return SentimentAccumulator()

    def add(self, value, acc):
        payload = value.get("payload", {})
        if isinstance(payload, str):
            payload = json.loads(payload)

        text = payload.get("text", "")
        sentiment, score = analyze_sentiment(text)

        if sentiment == "positive":
            acc.positive += 1
        elif sentiment == "negative":
            acc.negative += 1
        else:
            acc.neutral += 1
        acc.scores.append(score)
        return acc

    def get_result(self, acc):
        total = acc.positive + acc.negative + acc.neutral
        if total == 0:
            return {
                "total_comments": 0,
                "positive_count": 0, "negative_count": 0, "neutral_count": 0,
                "positive_ratio": 0.0, "negative_ratio": 0.0, "neutral_ratio": 1.0,
                "sentiment_score": 0.0,
            }

        avg_score = sum(acc.scores) / len(acc.scores) if acc.scores else 0.0

        return {
            "total_comments": total,
            "positive_count": acc.positive,
            "negative_count": acc.negative,
            "neutral_count": acc.neutral,
            "positive_ratio": round(acc.positive / total, 3),
            "negative_ratio": round(acc.negative / total, 3),
            "neutral_ratio": round(acc.neutral / total, 3),
            "sentiment_score": round(avg_score, 3),
        }

    def merge(self, a, b):
        result = SentimentAccumulator()
        result.positive = a.positive + b.positive
        result.negative = a.negative + b.negative
        result.neutral = a.neutral + b.neutral
        result.scores = a.scores + b.scores
        return result


def create_sentiment_job(env: StreamExecutionEnvironment, config: FlinkJobConfig):
    """Create sentiment analysis streaming job.

    Pipeline:
      Kafka(raw_events) → filter(comment) → map(analyze_sentiment) →
      keyBy(room_id) → window(5min sliding, 30s slide) →
      aggregate(SentimentAggregator) → Kafka(sentiment_metrics)
    """
    row_type_info = Types.ROW_NAMED(
        ["event_id", "event_type", "timestamp", "room_id", "user_id", "payload"],
        [Types.STRING()] * 6,
    )
    json_deser = JsonRowDeserializationSchema.Builder() \
        .type_info(row_type_info).build()

    source = KafkaSource.builder() \
        .set_bootstrap_servers(config.kafka_brokers) \
        .set_topics(config.kafka_raw_events_topic) \
        .set_group_id(f"{config.kafka_consumer_group}-sentiment") \
        .set_starting_offsets(KafkaOffsetsInitializer.latest()) \
        .set_value_only_deserializer(json_deser) \
        .build()

    stream = env.from_source(
        source,
        WatermarkStrategy.for_bounded_out_of_orderness(Time.seconds(30)),
        "Kafka Raw Events Source",
    )

    # Filter comment events
    comment_stream = stream.filter(
        lambda e: e["event_type"] == "comment"
    ).name("Filter Comment Events")

    # Key by room_id
    keyed = comment_stream.key_by(lambda e: e["room_id"])

    # Apply 5-minute sliding window with 30-second slide
    windowed = keyed.window(
        SlidingEventTimeWindows.of(
            Time.seconds(config.sentiment_window_seconds),
            Time.seconds(config.sentiment_slide_seconds),
        )
    )

    # Aggregate sentiment
    metrics_stream = windowed.aggregate(
        SentimentAggregator(),
        accumulator_type=Types.PICKLED_BYTE_ARRAY(),
        output_type=Types.MAP(Types.STRING(), Types.STRING()),
    ).name("Aggregate Sentiment Metrics")

    # Sink to Kafka
    json_ser = JsonRowSerializationSchema.Builder() \
        .with_type_info(Types.MAP(Types.STRING(), Types.STRING())).build()

    sink = KafkaSink.builder() \
        .set_bootstrap_servers(config.kafka_brokers) \
        .set_record_serializer(
            KafkaRecordSerializationSchema.builder()
            .set_topic(config.kafka_sentiment_metrics_topic)
            .set_value_serialization_schema(json_ser)
            .build()
        ).build()

    metrics_stream.sink_to(sink).name("Kafka Sentiment Metrics Sink")
    return metrics_stream


if __name__ == "__main__":
    config = FlinkJobConfig.from_env()
    env = StreamExecutionEnvironment.get_execution_environment()
    env.set_parallelism(config.default_parallelism)

    create_sentiment_job(env, config)
    env.execute("Live Streaming - Sentiment Analysis Job")

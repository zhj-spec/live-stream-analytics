"""Generates realistic comment/chat events for live rooms."""

import math
import uuid
import random
from typing import Iterator, Optional

from simulator.models.room import Room, RoomCategory
from simulator.models.user import User
from simulator.models.product import Product
from simulator.models.event_envelope import EventEnvelope
from simulator.config import SimulatorConfig
from simulator.generators.user_generator import UserGenerator
from simulator.generators.product_generator import ProductGenerator


class CommentEventGenerator:
    """Generates chat comment events with realistic patterns.

    Comment patterns:
    - Rate scales with viewer count
    - Product mentions occur during product showcases
    - Sentiment templates vary by product/category
    - Burst patterns during flash sales or exciting moments
    """

    # Positive comment templates
    POSITIVE_TEMPLATES = [
        "这个{product}太好用了！",
        "已经下单了，期待收货！",
        "性价比超高，冲了！",
        "主播讲得很详细，种草了！",
        "这个颜色好看！",
        "买了{quantity}件，太划算了",
        "质量看起来不错",
        "主播推荐的都很靠谱",
        "已拍，坐等发货",
        "好价！外面卖{price}元呢",
        "无限回购！",
        "主播给个优惠券吧",
        "关注主播很久了，每次都有好东西",
        "这也太便宜了吧！",
        "秒了秒了！",
        "良心主播，支持！",
        "这款真的好用，上次买过",
        "给我妈也买了一个",
        "比实体店便宜太多了",
        "已加购，再看看其他的",
    ]

    NEUTRAL_TEMPLATES = [
        "这个多大码的？",
        "什么材质的？",
        "发什么快递？",
        "有运费险吗？",
        "能不能试一下？",
        "几号发货？",
        "支持七天无理由吗？",
        "有没有其他颜色？",
        "主播能再介绍一下吗？",
        "适合什么肤质？",
        "包邮吗？",
        "有没有优惠？",
        "和上次的一样吗？",
        "买两件有折扣吗？",
        "这个有说明书吗？",
    ]

    NEGATIVE_TEMPLATES = [
        "上次买的都坏了",
        "物流太慢了",
        "颜色和图片不一样",
        "有点贵了",
        "质量一般般吧",
        "上次收到的有瑕疵",
        "尺码偏小",
        "不如我在别家买的",
        "感觉不值这个价",
        "主播别忽悠了",
    ]

    def __init__(self, config: SimulatorConfig, user_generator: UserGenerator,
                 product_generator: ProductGenerator):
        self.config = config
        self.user_generator = user_generator
        self.product_generator = product_generator

    def generate_events(self, room: Room, current_time: float,
                        active_products: list[str] | None = None) -> list[EventEnvelope]:
        """Generate comment events for a room.

        Args:
            room: The live room.
            current_time: Current unix timestamp.
            active_products: Currently showcased product IDs.

        Returns:
            List of comment EventEnvelope events.
        """
        if not room.is_live:
            return []

        events: list[EventEnvelope] = []

        # Comment rate scales with viewer count
        viewer_count = max(room.current_viewers, 1)
        comments_per_minute_base = random.uniform(
            *self.config.comments_per_minute_range)
        # Scale by viewer count (diminishing returns)
        comment_rate = comments_per_minute_base * math.log10(viewer_count) / 3
        # Convert to per-second rate
        comment_prob = comment_rate / 60.0

        # Determine number of comments this tick
        num_comments = 0
        for _ in range(viewer_count // 100 + 1):
            if random.random() < comment_prob:
                num_comments += 1

        # Cap for performance
        num_comments = min(num_comments, 50)

        for _ in range(num_comments):
            user = self.user_generator.random_user()
            comment_id = f"cmt_{uuid.uuid4().hex[:12]}"
            text = self._generate_comment_text(room, user, active_products)

            mentions_product = False
            product_id = ""
            if active_products and random.random() < self.config.comment_product_mention_prob:
                product_id = random.choice(active_products)
                mentions_product = True

            events.append(EventEnvelope.comment(
                room_id=room.room_id,
                user_id=user.user_id,
                comment_id=comment_id,
                text=text,
                product_id=product_id,
                mentions_product=mentions_product,
            ))

        room.total_comments += len(events)
        return events

    def _generate_comment_text(self, room: Room, user: User,
                                active_products: list[str] | None = None) -> str:
        """Generate a realistic comment text based on context."""
        # Sentiment distribution: ~60% positive, 25% neutral, 15% negative
        sentiment_roll = random.random()

        product_name = ""
        if active_products:
            product = self.product_generator.get_product(random.choice(active_products))
            if product:
                product_name = product.product_name

        if sentiment_roll < 0.60:
            templates = self.POSITIVE_TEMPLATES
        elif sentiment_roll < 0.85:
            templates = self.NEUTRAL_TEMPLATES
        else:
            templates = self.NEGATIVE_TEMPLATES

        template = random.choice(templates)
        price = random.uniform(50, 500)
        quantity = random.randint(1, 5)

        return template.format(
            product=product_name or "商品",
            price=f"{price:.0f}",
            quantity=quantity,
        )



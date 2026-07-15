"""Generates live rooms with realistic attributes and scheduling."""

import uuid
import random
from typing import Optional

from simulator.models.room import Room, RoomStatus, RoomCategory
from simulator.config import SimulatorConfig


class RoomGenerator:
    """Generates and manages live-streaming rooms.

    Creates rooms with realistic distributions:
    - Category distribution follows market trends (fashion 25%, beauty 20%, etc.)
    - Host names use realistic patterns
    - Follower counts follow power-law distribution
    """

    CATEGORY_WEIGHTS = {
        RoomCategory.FASHION: 0.25,
        RoomCategory.BEAUTY: 0.20,
        RoomCategory.FOOD: 0.15,
        RoomCategory.ELECTRONICS: 0.12,
        RoomCategory.HOME: 0.10,
        RoomCategory.HEALTH: 0.05,
        RoomCategory.JEWELRY: 0.04,
        RoomCategory.BABY: 0.03,
        RoomCategory.SPORTS: 0.03,
        RoomCategory.AUTO: 0.02,
        RoomCategory.BOOKS: 0.01,
    }

    HOST_NAMES_POOL = [
        "时尚达人小美", "数码评测老王", "美食探店李大嘴", "美妆教主Coco",
        "健身教练阿强", "宝妈好物推荐", "珠宝鉴定师老张", "家居设计师Linda",
        "潮流穿搭杰克", "护肤专家小雪", "零食试吃员胖胖", "电子产品发烧友Mark",
        "茶叶品鉴师老陈", "汽车评论员大刘", "母婴顾问Amy", "图书推荐官小周",
        "运动装备控小飞", "健康养生堂老吴", "宠物用品达人Mia", "旅行装备推荐官",
    ]

    ROOM_NAME_TEMPLATES = [
        "{host}的{category}直播间",
        "{host}带你选好{category}",
        "【爆款】{host}{category}专场",
        "{host}粉丝福利{category}专场",
        "超值{category}秒杀|{host}",
        "{host}品质{category}推荐",
    ]

    def __init__(self, config: SimulatorConfig):
        self.config = config
        self.rooms: dict[str, Room] = {}
        self._category_choices = list(self.CATEGORY_WEIGHTS.keys())
        self._category_probs = list(self.CATEGORY_WEIGHTS.values())

    def generate_rooms(self) -> list[Room]:
        """Generate all rooms based on config.

        Returns:
            List of generated Room instances.
        """
        used_hosts: set[str] = set()
        for i in range(self.config.num_rooms):
            room = self._create_room(i, used_hosts)
            self.rooms[room.room_id] = room
        return list(self.rooms.values())

    def _create_room(self, index: int, used_hosts: set[str]) -> Room:
        """Create a single room with realistic attributes."""
        # Pick a unique host
        host_name = self.HOST_NAMES_POOL[index % len(self.HOST_NAMES_POOL)]
        if host_name in used_hosts:
            host_name = f"{host_name}_{index}"
        used_hosts.add(host_name)

        category = random.choices(self._category_choices,
                                   weights=self._category_probs, k=1)[0]

        # Follower count: power-law-ish distribution
        follower_count = int(random.expovariate(1 / 50000) + 1000)
        follower_count = min(follower_count, 5000000)

        # Historical averages
        avg_viewers = max(50, int(follower_count * random.uniform(0.001, 0.05)))
        avg_gmv = avg_viewers * random.uniform(2.0, 20.0)

        room_name_template = random.choice(self.ROOM_NAME_TEMPLATES)
        room_name = room_name_template.format(
            host=host_name,
            category=self._category_label(category),
        )

        return Room(
            room_id=f"room_{index:04d}",
            room_name=room_name,
            host_id=f"host_{index:04d}",
            host_name=host_name,
            category=category,
            title=f"【{self._category_label(category)}】{host_name}直播间",
            tags=self._generate_tags(category),
            follower_count=follower_count,
            avg_viewers_historical=avg_viewers,
            avg_gmv_historical=avg_gmv,
            expected_duration_minutes=random.randint(
                self.config.room_duration_min,
                self.config.room_duration_max,
            ),
        )

    def _generate_tags(self, category: RoomCategory) -> list[str]:
        """Generate relevant tags for a room category."""
        tag_pool = {
            RoomCategory.FASHION: ["穿搭", "潮流", "新款", "百搭", "显瘦", "春装", "冬装"],
            RoomCategory.FOOD: ["美食", "零食", "特产", "健康", "方便速食", "下午茶"],
            RoomCategory.ELECTRONICS: ["数码", "手机", "耳机", "智能", "性价比", "新品"],
            RoomCategory.BEAUTY: ["美妆", "护肤", "口红", "面膜", "彩妆", "防晒"],
            RoomCategory.HOME: ["家居", "收纳", "清洁", "装饰", "实用", "懒人神器"],
            RoomCategory.SPORTS: ["运动", "健身", "户外", "跑步", "瑜伽", "装备"],
            RoomCategory.BABY: ["母婴", "奶粉", "纸尿裤", "玩具", "辅食", "育儿"],
            RoomCategory.BOOKS: ["图书", "畅销", "经典", "育儿书", "小说", "学习"],
            RoomCategory.AUTO: ["汽车", "车载", "装饰", "清洗", "工具", "自驾"],
            RoomCategory.JEWELRY: ["珠宝", "项链", "手镯", "翡翠", "黄金", "银饰"],
            RoomCategory.HEALTH: ["健康", "养生", "保健品", "体检", "按摩", "中医"],
            RoomCategory.GENERAL: ["爆款", "秒杀", "福利", "特价", "包邮"],
        }
        pool = tag_pool.get(category, tag_pool[RoomCategory.GENERAL])
        return random.sample(pool, min(len(pool), random.randint(3, 5)))

    @staticmethod
    def _category_label(category: RoomCategory) -> str:
        labels = {
            RoomCategory.FASHION: "时尚穿搭",
            RoomCategory.FOOD: "美食",
            RoomCategory.ELECTRONICS: "数码电子",
            RoomCategory.BEAUTY: "美妆护肤",
            RoomCategory.HOME: "家居生活",
            RoomCategory.SPORTS: "运动户外",
            RoomCategory.BABY: "母婴用品",
            RoomCategory.BOOKS: "图书",
            RoomCategory.AUTO: "汽车用品",
            RoomCategory.JEWELRY: "珠宝饰品",
            RoomCategory.HEALTH: "健康养生",
            RoomCategory.GENERAL: "综合",
        }
        return labels.get(category, "综合")

    def get_room(self, room_id: str) -> Optional[Room]:
        """Get a room by ID."""
        return self.rooms.get(room_id)

    def get_active_rooms(self) -> list[Room]:
        """Get all currently live rooms."""
        return [r for r in self.rooms.values() if r.is_live]

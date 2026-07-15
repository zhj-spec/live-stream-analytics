"""Generates realistic platform users with demographic diversity."""

import uuid
import random
from typing import Optional

from simulator.models.user import User, Gender, AgeGroup, CityTier
from simulator.config import SimulatorConfig


class UserGenerator:
    """Generates a pool of platform users.

    Demographics follow realistic distributions:
    - Gender: ~48% male, ~50% female, ~2% unknown
    - Age: 18-24 (25%), 25-34 (40%), 35-44 (25%), 45+ (10%)
    - City tier: T1 (12%), T2 (28%), T3 (35%), T4 (25%)
    - Purchase propensity: right-skewed (most users rarely buy)
    """

    GENDER_WEIGHTS = {Gender.MALE: 0.48, Gender.FEMALE: 0.50, Gender.UNKNOWN: 0.02}
    AGE_WEIGHTS = {AgeGroup.AGE_18_24: 0.25, AgeGroup.AGE_25_34: 0.40,
                   AgeGroup.AGE_35_44: 0.25, AgeGroup.AGE_45_PLUS: 0.10}
    TIER_WEIGHTS = {CityTier.T1: 0.12, CityTier.T2: 0.28,
                    CityTier.T3: 0.35, CityTier.T4: 0.25}

    NICKNAME_PREFIXES = ["小", "大", "老", "阿", "胖", "瘦", "高", "爱", "超级", "快乐"]
    NICKNAME_SUFFIXES = ["猫", "鱼", "熊", "虎", "兔", "龙", "凤", "星星", "月亮",
                         "美食家", "玩家", "控", "迷", "达人", "小白", "专家"]

    def __init__(self, config: SimulatorConfig):
        self.config = config
        self.users: dict[str, User] = {}

    def generate_users(self) -> list[User]:
        """Generate all users based on config.

        Returns:
            List of generated User instances.
        """
        for i in range(self.config.num_users):
            user = self._create_user(i)
            self.users[user.user_id] = user
        return list(self.users.values())

    def _create_user(self, index: int) -> User:
        """Create a single user with realistic demographics."""
        gender = random.choices(list(self.GENDER_WEIGHTS.keys()),
                                 weights=list(self.GENDER_WEIGHTS.values()), k=1)[0]
        age_group = random.choices(list(self.AGE_WEIGHTS.keys()),
                                    weights=list(self.AGE_WEIGHTS.values()), k=1)[0]
        city_tier = random.choices(list(self.TIER_WEIGHTS.keys()),
                                    weights=list(self.TIER_WEIGHTS.values()), k=1)[0]

        # Nickname
        prefix = random.choice(self.NICKNAME_PREFIXES)
        suffix = random.choice(self.NICKNAME_SUFFIXES)
        nickname = f"{prefix}{suffix}{random.randint(0, 999):03d}"

        # Category preferences (each user likes 1-4 categories)
        from simulator.models.room import RoomCategory
        categories = list(RoomCategory)
        num_prefs = random.randint(1, 4)
        preferred = random.sample(categories, num_prefs)
        prefs = {cat.value: round(random.uniform(0.3, 1.0), 2) for cat in preferred}

        # Purchase propensity: most users < 0.1, some whales > 0.5
        purchase_propensity = round(random.betavariate(1.5, 8.0), 3)

        # Comment rate: correlated with purchase propensity
        comment_propensity = round(random.betavariate(2.0, 12.0), 3)

        # Watch time: depends on age group
        watch_mean = {
            AgeGroup.AGE_18_24: random.uniform(120, 600),
            AgeGroup.AGE_25_34: random.uniform(180, 900),
            AgeGroup.AGE_35_44: random.uniform(240, 1200),
            AgeGroup.AGE_45_PLUS: random.uniform(300, 1800),
        }[age_group]

        # Price sensitivity: inversely correlated with city tier
        price_sensitivity = {
            CityTier.T1: random.uniform(0.2, 0.5),
            CityTier.T2: random.uniform(0.3, 0.6),
            CityTier.T3: random.uniform(0.4, 0.8),
            CityTier.T4: random.uniform(0.5, 0.9),
        }[city_tier]

        # Purchase history
        total_orders = int(random.expovariate(1 / 5))
        total_spent = total_orders * random.uniform(20, 200)

        return User(
            user_id=f"user_{index:06d}",
            nickname=nickname,
            gender=gender,
            age_group=age_group,
            city_tier=city_tier,
            category_preferences=prefs,
            purchase_propensity=purchase_propensity,
            comment_propensity=comment_propensity,
            watch_time_mean_seconds=watch_mean,
            price_sensitivity=price_sensitivity,
            total_orders=total_orders,
            total_spent=round(total_spent, 2),
        )

    def get_user(self, user_id: str) -> Optional[User]:
        return self.users.get(user_id)

    def random_user(self) -> User:
        """Get a random user from the pool."""
        return random.choice(list(self.users.values()))

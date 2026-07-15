"""User model representing a platform user/viewer."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class Gender(str, Enum):
    MALE = "male"
    FEMALE = "female"
    UNKNOWN = "unknown"


class AgeGroup(str, Enum):
    AGE_18_24 = "18-24"
    AGE_25_34 = "25-34"
    AGE_35_44 = "35-44"
    AGE_45_PLUS = "45+"


class CityTier(str, Enum):
    T1 = "T1"  # First-tier cities
    T2 = "T2"
    T3 = "T3"
    T4 = "T4"


@dataclass
class User:
    """A platform user with demographic profile and behavior preferences."""

    user_id: str
    nickname: str
    gender: Gender = Gender.UNKNOWN
    age_group: AgeGroup = AgeGroup.AGE_25_34
    city_tier: CityTier = CityTier.T2

    # Preferences (category affinity weights, 0.0-1.0)
    category_preferences: dict[str, float] = field(default_factory=dict)

    # Behavioral traits
    purchase_propensity: float = 0.15  # Probability of buying when viewing product
    comment_propensity: float = 0.08   # Probability of commenting per minute
    watch_time_mean_seconds: float = 300.0  # Average watch session duration
    price_sensitivity: float = 0.5     # 0=insensitive, 1=very sensitive

    # Account info
    registration_date: str = ""
    last_active_date: str = ""
    total_orders: int = 0
    total_spent: float = 0.0

    def affinity_for_category(self, category: str) -> float:
        """Get user's affinity for a given product category (0.0-1.0)."""
        return self.category_preferences.get(category, 0.1)

    def to_dict(self) -> dict:
        return {
            "user_id": self.user_id,
            "nickname": self.nickname,
            "gender": self.gender.value,
            "age_group": self.age_group.value,
            "city_tier": self.city_tier.value,
            "purchase_propensity": self.purchase_propensity,
            "total_orders": self.total_orders,
            "total_spent": self.total_spent,
        }

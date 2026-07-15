"""Product model for items sold in live-streaming rooms."""

from dataclasses import dataclass, field
from enum import Enum


class ProductCategory(str, Enum):
    FASHION = "fashion"
    FOOD = "food"
    ELECTRONICS = "electronics"
    BEAUTY = "beauty"
    HOME = "home"
    SPORTS = "sports"
    BABY = "baby"
    BOOKS = "books"
    AUTO = "auto"
    JEWELRY = "jewelry"
    HEALTH = "health"
    GENERAL = "general"


@dataclass
class Product:
    """A product sold through live-streaming e-commerce."""

    product_id: str
    product_name: str
    category: ProductCategory
    brand: str = ""
    price: float = 0.0
    cost_price: float = 0.0
    stock: int = 1000
    description: str = ""
    image_url: str = ""

    # Live-stream specific attributes
    show_count: int = 0          # Times shown in live rooms
    mention_count: int = 0       # Times mentioned in comments
    order_count: int = 0         # Total orders placed
    total_gmv: float = 0.0       # Total sales amount for this product
    positive_mentions: int = 0
    negative_mentions: int = 0

    @property
    def margin(self) -> float:
        if self.price == 0:
            return 0.0
        return (self.price - self.cost_price) / self.price

    @property
    def avg_order_value(self) -> float:
        if self.order_count == 0:
            return 0.0
        return self.total_gmv / self.order_count

    def to_dict(self) -> dict:
        return {
            "product_id": self.product_id,
            "product_name": self.product_name,
            "category": self.category.value,
            "brand": self.brand,
            "price": self.price,
            "cost_price": self.cost_price,
            "stock": self.stock,
            "order_count": self.order_count,
            "total_gmv": self.total_gmv,
        }

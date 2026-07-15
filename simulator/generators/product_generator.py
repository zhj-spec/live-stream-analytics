"""Generates realistic product catalogs for live-streaming e-commerce."""

import uuid
import random
from typing import Optional

from simulator.models.product import Product, ProductCategory
from simulator.config import SimulatorConfig


class ProductGenerator:
    """Generates products with realistic pricing and categories.

    Category distribution and pricing follows e-commerce market patterns.
    """

    CATEGORY_WEIGHTS = {
        ProductCategory.FASHION: 0.20,
        ProductCategory.FOOD: 0.15,
        ProductCategory.BEAUTY: 0.15,
        ProductCategory.ELECTRONICS: 0.10,
        ProductCategory.HOME: 0.12,
        ProductCategory.HEALTH: 0.06,
        ProductCategory.SPORTS: 0.05,
        ProductCategory.BABY: 0.05,
        ProductCategory.JEWELRY: 0.04,
        ProductCategory.AUTO: 0.03,
        ProductCategory.BOOKS: 0.03,
        ProductCategory.GENERAL: 0.02,
    }

    PRICE_RANGES = {
        ProductCategory.FASHION: (29, 599),
        ProductCategory.FOOD: (9, 199),
        ProductCategory.BEAUTY: (19, 499),
        ProductCategory.ELECTRONICS: (49, 2999),
        ProductCategory.HOME: (19, 899),
        ProductCategory.HEALTH: (29, 399),
        ProductCategory.SPORTS: (29, 799),
        ProductCategory.BABY: (19, 499),
        ProductCategory.JEWELRY: (99, 9999),
        ProductCategory.AUTO: (19, 599),
        ProductCategory.BOOKS: (9, 99),
        ProductCategory.GENERAL: (9, 299),
    }

    PRODUCT_NAME_TEMPLATES = {
        ProductCategory.FASHION: [
            "韩版宽松{adj}T恤", "高腰显瘦牛仔裤", "纯棉{adj}连衣裙", "气质{adj}风衣外套",
            "百搭{adj}针织衫", "潮流{adj}卫衣", "复古{adj}衬衫", "性感{adj}吊带裙",
        ],
        ProductCategory.FOOD: [
            "网红{adj}坚果礼盒", "进口{adj}巧克力", "手工{adj}牛肉干", "有机{adj}蜂蜜",
            "低脂{adj}代餐饼干", "新鲜{adj}水果干", "特产{adj}螺蛳粉", "醇香{adj}咖啡豆",
        ],
        ProductCategory.BEAUTY: [
            "{adj}保湿面膜", "持久{adj}口红", "温和{adj}洗面奶", "补水{adj}精华液",
            "{adj}眼影盘", "防晒{adj}隔离霜", "修护{adj}面霜", "控油{adj}散粉",
        ],
        ProductCategory.ELECTRONICS: [
            "降噪{adj}蓝牙耳机", "快充{adj}充电宝", "高清{adj}摄像头", "智能{adj}手表",
            "{adj}手机壳套装", "便携{adj}蓝牙音箱", "高速{adj}数据线", "无线{adj}鼠标",
        ],
        ProductCategory.HOME: [
            "多功能{adj}收纳盒", "懒人{adj}拖把", "静音{adj}加湿器", "便携{adj}榨汁杯",
            "{adj}床上四件套", "智能{adj}台灯", "折叠{adj}置物架", "防滑{adj}地垫",
        ],
        ProductCategory.SPORTS: [
            "透气{adj}运动T恤", "专业{adj}瑜伽垫", "减震{adj}跑步鞋", "便携{adj}筋膜枪",
            "{adj}运动水壶", "速干{adj}毛巾", "防滑{adj}登山杖", "静音{adj}健腹轮",
        ],
        ProductCategory.BABY: [
            "柔软{adj}婴儿湿巾", "安全{adj}积木玩具", "有机{adj}米粉", "透气{adj}纸尿裤",
            "{adj}儿童绘本", "防摔{adj}学饮杯", "可爱{adj}安抚玩偶", "纯棉{adj}婴儿服",
        ],
        ProductCategory.JEWELRY: [
            "18K金{adj}项链", "天然{adj}珍珠耳环", "翡翠{adj}手镯", "碎钻{adj}戒指",
            "纯银{adj}手链", "玫瑰金{adj}锁骨链", "和田玉{adj}吊坠", "水晶{adj}胸针",
        ],
    }

    ADJECTIVES = ["新款", "爆款", "经典", "时尚", "高端", "简约", "可爱", "奢华",
                  "复古", "潮流", "品质", "舒适", "实用", "精致", "优雅", "高级"]

    BRANDS = ["优品", "佳选", "臻品", "惠选", "尚品", "好物", "严选", "乐购",
              "品优", "美佳", "优选", "至臻", "精选", "质造", "匠心"]

    def __init__(self, config: SimulatorConfig):
        self.config = config
        self.products: dict[str, Product] = {}

    def generate_products(self) -> list[Product]:
        """Generate all products based on config.

        Returns:
            List of generated Product instances.
        """
        for i in range(self.config.num_products):
            product = self._create_product(i)
            self.products[product.product_id] = product
        return list(self.products.values())

    def _create_product(self, index: int) -> Product:
        """Create a single product with realistic attributes."""
        category = random.choices(list(self.CATEGORY_WEIGHTS.keys()),
                                   weights=list(self.CATEGORY_WEIGHTS.values()), k=1)[0]

        price_range = self.PRICE_RANGES[category]
        # Price: use triangular distribution centered on lower-middle of range
        low, high = price_range
        price = round(random.triangular(low, high, low + (high - low) * 0.3), 2)

        cost_mult = random.uniform(0.3, 0.7)  # 30-70% cost ratio
        cost_price = round(price * cost_mult, 2)

        # Product name
        templates = self.PRODUCT_NAME_TEMPLATES.get(category, ["{adj}商品{idx}"])
        name_template = random.choice(templates)
        adj = random.choice(self.ADJECTIVES)
        product_name = name_template.format(adj=adj, idx=index)

        # Brand
        brand = f"{random.choice(self.BRANDS)}{random.choice(self.BRANDS)}"

        return Product(
            product_id=f"prod_{index:04d}",
            product_name=product_name,
            category=category,
            brand=brand,
            price=price,
            cost_price=cost_price,
            stock=random.randint(100, 10000),
            description=f"{adj}{product_name}，{brand}品牌，品质保证，直播间专享优惠价",
        )

    def get_product(self, product_id: str) -> Optional[Product]:
        return self.products.get(product_id)

    def get_products_by_category(self, category: ProductCategory) -> list[Product]:
        return [p for p in self.products.values() if p.category == category]

    def random_product(self, category: Optional[ProductCategory] = None) -> Product:
        if category:
            candidates = self.get_products_by_category(category)
            if candidates:
                return random.choice(candidates)
        return random.choice(list(self.products.values()))

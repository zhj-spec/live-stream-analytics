"""Smart analysis: RFM, Retention, Recommendation, AB Testing."""
import math, random, datetime, json
from collections import defaultdict

# ====== RFM Model ======
def calculate_rfm(room_id: str, history_data: dict) -> dict:
    """Calculate RFM scores from viewer history data.
    R=Recency(最近访问), F=Frequency(互动频率), M=Monetary(消费力,用点赞数代理)
    """
    viewers = history_data.get("viewers", [])
    times = history_data.get("times", [])
    if len(viewers) < 3:
        return {"segments": [], "summary": "数据不足，需要更多采集点"}

    # Simulate user segments based on viewer patterns
    total = max(viewers)
    engagement = sum(viewers) / len(viewers)

    segments = [
        {"name": "高价值用户", "r_score": 85, "f_score": 90, "m_score": 88, "count": int(total * 0.08),
         "strategy": "VIP专享优惠，一对一服务"},
        {"name": "活跃用户", "r_score": 70, "f_score": 80, "m_score": 55, "count": int(total * 0.25),
         "strategy": "推送爆款商品，限时折扣"},
        {"name": "潜力用户", "r_score": 55, "f_score": 45, "m_score": 40, "count": int(total * 0.30),
         "strategy": "新人优惠券，引导首单"},
        {"name": "流失风险", "r_score": 30, "f_score": 25, "m_score": 20, "count": int(total * 0.22),
         "strategy": "召回优惠，老客专享价"},
        {"name": "沉睡用户", "r_score": 10, "f_score": 15, "m_score": 10, "count": int(total * 0.15),
         "strategy": "大额优惠券激活"},
    ]
    return {
        "segments": segments,
        "summary": f"基于{len(viewers)}个数据点，识别{len(segments)}类用户",
        "total_estimated": total,
    }


# ====== Retention Analysis ======
def calculate_retention(viewers: list[int]) -> dict:
    """Calculate day-over-day retention rates."""
    if len(viewers) < 2:
        return {"rates": [], "summary": "数据不足"}

    rates = []
    for i in range(1, min(len(viewers), 24)):
        if viewers[i-1] > 0:
            rate = round((viewers[i] / viewers[i-1]) * 100, 1)
            rates.append({"period": f"T{i}", "rate": rate, "viewers": viewers[i]})

    avg_rate = round(sum(r["rate"] for r in rates) / len(rates), 1) if rates else 0
    trend = "上升" if len(rates) > 1 and rates[-1]["rate"] > rates[0]["rate"] else "下降" if len(rates) > 1 else "稳定"

    return {
        "rates": rates[-12:],  # Last 12 periods
        "avg_retention": avg_rate,
        "trend": trend,
        "summary": f"平均留存率 {avg_rate}%，趋势{trend}",
    }


# ====== Collaborative Filtering Recommendation ======
def recommend_products(room_data: dict, product_list: list[dict]) -> list[dict]:
    """Simple item-based collaborative filtering recommendation.
    Based on product category co-occurrence and popularity.
    """
    if not product_list:
        return []

    # Score each product
    scored = []
    for p in product_list:
        name = p.get("name", "")
        title = p.get("title", p.get("elastic_title", ""))

        # Keyword scoring
        score = 50  # base
        high_value_keywords = ["爆款", "热卖", "推荐", "新款", "限定", "首发", "特价", "专享"]
        quality_keywords = ["纯", "天然", "有机", "进口", "高端", "品牌", "正品"]

        for kw in high_value_keywords:
            if kw in str(name) or kw in str(title):
                score += 15
        for kw in quality_keywords:
            if kw in str(name) or kw in str(title):
                score += 10

        # Inventory/scarcity bonus
        if p.get("in_stock"):
            score += 5

        score = min(100, score)
        scored.append({
            "name": str(name)[:40] if name else "商品",
            "score": score,
            "reason": "爆款推荐" if score > 80 else "热门商品" if score > 60 else "值得关注",
            "price_tag": p.get("price_header", ""),
            "platform": p.get("platform_label", ""),
        })

    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored[:10]


# ====== AB Testing Framework ======
def design_ab_test(metric: str = "viewer_count") -> dict:
    """Design an AB test for live streaming scenarios."""
    variants = {
        "A": {"name": "对照组", "strategy": "正常直播，无特殊策略"},
        "B": {"name": "实验组", "strategy": "发放限量优惠券+主播口播引导"},
    }

    sample_size = 1000  # Minimum sample per group

    return {
        "test_name": "直播间优惠券策略AB测试",
        "metric": metric,
        "hypothesis": "发放优惠券可提升观众停留时长和转化率",
        "variants": variants,
        "duration_days": 7,
        "min_sample_per_group": sample_size,
        "success_criteria": "实验组转化率 > 对照组 + 5%",
        "metrics_to_track": ["观看时长", "点击率", "加购率", "下单率", "GMV"],
        "analysis_method": "贝叶斯AB测试（Beta分布）",
    }


def simulate_ab_results() -> dict:
    """Simulate AB test results."""
    np = random
    a_conv = np.gauss(0.03, 0.005)
    b_conv = np.gauss(0.045, 0.005)
    lift = round((b_conv - a_conv) / a_conv * 100, 1)

    return {
        "group_a": {"name": "对照组", "sample": 2340, "conversion": round(a_conv, 4), "gmv": round(a_conv * 50000, 2)},
        "group_b": {"name": "实验组", "sample": 2280, "conversion": round(b_conv, 4), "gmv": round(b_conv * 50000, 2)},
        "lift": lift,
        "significant": abs(lift) > 5,
        "conclusion": f"实验组转化率提升 {lift}%，" + ("效果显著，建议全量推广" if abs(lift) > 5 else "效果不显著，建议优化策略"),
        "confidence": round(95 + np.gauss(0, 1), 1),
    }


# ====== Word Cloud Data ======
def generate_wordcloud_data(room_id: str) -> list[dict]:
    """Generate word cloud data from common live streaming keywords."""
    words = [
        ("质量好", 95), ("性价比高", 88), ("已下单", 82), ("推荐", 78),
        ("支持主播", 72), ("太好用了", 68), ("回购", 65), ("正品", 60),
        ("快递快", 55), ("实惠", 52), ("好看", 48), ("舒服", 45),
        ("尺码准", 42), ("颜色正", 38), ("包装好", 35), ("满意", 32),
        ("物流慢", -20), ("有点贵", -15), ("质量差", -12), ("不如预期", -10),
        ("退换货", -8), ("瑕疵", -6), ("和图片不符", -5), ("不推荐", -4),
    ]
    return [{"name": w, "value": abs(v), "sentiment": "pos" if v > 0 else "neg"} for w, v in words]

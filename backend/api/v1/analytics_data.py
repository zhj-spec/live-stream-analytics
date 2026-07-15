"""Analytics API with smart insights."""
from fastapi import APIRouter, Depends
from backend.middleware.auth import require_auth
from backend.models.user import User

router = APIRouter(prefix="/analytics", tags=["analytics-data"])


@router.get("/room/{room_id}/full")
async def get_full_analysis(room_id: str, _user: User = Depends(require_auth)):
    """Complete analysis: history + prediction + scores + anomalies."""
    try:
        from backend.services.direct_fetcher import (
            get_room_history, get_douyin_room, DOUYIN_COOKIE_FILE,
            predict_trend, score_products, detect_anomalies, record_history,
        )
        cookie = ""
        try:
            with open(DOUYIN_COOKIE_FILE) as f: cookie = f.read().strip()
        except: pass

        current = get_douyin_room(room_id, cookie) if cookie else {}
        if current: record_history(room_id, current)

        history = get_room_history(room_id)
        viewer_series = [s["data"] for s in history.get("series", []) if s["name"] == "观众"]
        viewers = viewer_series[0] if viewer_series else []

        prediction = predict_trend(viewers, 10) if viewers else {}
        scores = score_products(current) if current else []
        for s in scores:
            if s["name"] == "近期增长趋势":
                d = prediction.get("direction", "stable")
                c = prediction.get("confidence", 0)
                s["score"] = max(0, min(100, round(50 + (prediction.get("slope", 0) * 100), 1)))
                s["detail"] = f"趋势: {d}, 置信度: {c*100:.0f}%"
                s["status"] = "excellent" if d == "up" and c > 0.5 else "good" if d == "up" else "normal"

        anomalies = detect_anomalies(viewers)
        times = history.get("series", [{}])[0].get("timestamps", []) if history.get("series") else []

        return {
            "room_id": room_id, "current": current,
            "summary": history.get("summary", {}),
            "prediction": prediction, "scores": scores,
            "anomalies": anomalies, "viewers": viewers, "times": times,
            "data_points": len(viewers),
        }
    except Exception as e:
        return {"room_id": room_id, "error": str(e), "viewers": [], "prediction": {}}


@router.get("/room/{room_id}/gmv")
async def get_gmv_estimate(room_id: str, _user: User = Depends(require_auth)):
    try:
        from backend.services.direct_fetcher import get_douyin_room, estimate_gmv, DOUYIN_COOKIE_FILE
        cookie = ""
        try:
            with open(DOUYIN_COOKIE_FILE) as f: cookie = f.read().strip()
        except: pass
        data = get_douyin_room(room_id, cookie) if cookie else {}
        if data:
            gmv = estimate_gmv(
                data.get("viewers", 0),
                data.get("like_count", 0),
                data.get("cart_items", 0),
                data.get("has_commerce", False),
            )
            return {"room_id": room_id, "gmv": gmv}
        return {"room_id": room_id, "gmv": {"gmv": 0, "error": "No data"}}
    except Exception as e:
        return {"room_id": room_id, "gmv": {"gmv": 0, "error": str(e)}}


@router.get("/room/{room_id}/products")
async def get_products(room_id: str, _user: User = Depends(require_auth)):
    try:
        from backend.services.direct_fetcher import get_room_products, DOUYIN_COOKIE_FILE
        cookie = ""
        try:
            with open(DOUYIN_COOKIE_FILE) as f: cookie = f.read().strip()
        except: pass
        products = get_room_products(room_id, cookie) if cookie else []
        return {"room_id": room_id, "products": products, "total": len(products)}
    except Exception as e:
        return {"room_id": room_id, "products": [], "total": 0, "error": str(e)}


@router.get("/room/{room_id}/current")
async def get_current(room_id: str, _user: User = Depends(require_auth)):
    try:
        from backend.services.direct_fetcher import get_douyin_room, record_history, DOUYIN_COOKIE_FILE
        cookie = ""
        try:
            with open(DOUYIN_COOKIE_FILE) as f: cookie = f.read().strip()
        except: pass
        data = get_douyin_room(room_id, cookie) if cookie else None
        if data:
            record_history(room_id, data)
            return {"room_id": room_id, **data}
        return {"room_id": room_id, "viewers": 0, "error": "No data"}
    except Exception as e:
        return {"room_id": room_id, "viewers": 0, "error": str(e)}

@router.get("/room/{room_id}/export")
async def export_room_data(room_id: str, _user: User = Depends(require_auth)):
    """Export room data as JSON (frontend can convert to CSV/Excel)."""
    try:
        from backend.services.direct_fetcher import get_room_history, get_room_products, DOUYIN_COOKIE_FILE
        cookie = ""
        try:
            with open(DOUYIN_COOKIE_FILE) as f: cookie = f.read().strip()
        except: pass
        history = get_room_history(room_id)
        products = []
        if cookie:
            from backend.services.direct_fetcher import get_room_products
            products = get_room_products(room_id, cookie)
        return {
            "room_id": room_id,
            "export_time": __import__('datetime').datetime.now().isoformat(),
            "history": history,
            "products": products,
        }
    except Exception as e:
        return {"error": str(e)}

@router.get("/search/live")
async def search_live_rooms(q: str = "", _user: User = Depends(require_auth)):
    """Search live rooms by keyword or category."""
    import requests as req
    try:
        from backend.services.direct_fetcher import DOUYIN_COOKIE_FILE
        cookie = ""
        with open(DOUYIN_COOKIE_FILE) as f: cookie = f.read().strip()
        H = {"User-Agent": "Mozilla/5.0", "Cookie": cookie}
        # Douyin search API
        r = req.get(f"https://live.douyin.com/webcast/web/feed/?type=search&keyword={q}&count=10", headers=H, timeout=10)
        data = r.json()
        rooms = data.get("data", [])
        results = []
        for rm in (rooms or [])[:10]:
            room = rm.get("room", rm)
            results.append({
                "room_id": room.get("id_str", room.get("id", "")),
                "title": room.get("title", ""),
                "user_count": room.get("user_count_str", "0"),
                "owner": (room.get("owner", {}) or {}).get("nickname", ""),
                "cover": ((room.get("cover", {}) or {}).get("url_list", [""]) or [""])[0],
            })
        return {"results": results, "query": q, "total": len(results)}
    except Exception as e:
        return {"results": [], "query": q, "error": str(e)}

@router.get("/room/{room_id}/rfm")
async def get_rfm(room_id: str, _user: User = Depends(require_auth)):
    from backend.services.smart_analysis import calculate_rfm
    from backend.services.direct_fetcher import get_room_history
    history = get_room_history(room_id)
    viewer_data = [s["data"] for s in history.get("series", []) if s["name"] == "观众"]
    return {"room_id": room_id, "rfm": calculate_rfm(room_id, {
        "viewers": viewer_data[0] if viewer_data else [],
        "times": history.get("series", [{}])[0].get("timestamps", []) if history.get("series") else [],
    })}

@router.get("/room/{room_id}/retention")
async def get_retention(room_id: str, _user: User = Depends(require_auth)):
    from backend.services.smart_analysis import calculate_retention
    from backend.services.direct_fetcher import get_room_history
    history = get_room_history(room_id)
    viewer_data = [s["data"] for s in history.get("series", []) if s["name"] == "观众"]
    return {"room_id": room_id, "retention": calculate_retention(viewer_data[0] if viewer_data else [])}

@router.get("/room/{room_id}/recommend")
async def get_recommendations(room_id: str, _user: User = Depends(require_auth)):
    from backend.services.smart_analysis import recommend_products
    from backend.services.direct_fetcher import get_room_products, DOUYIN_COOKIE_FILE, get_douyin_room
    cookie = ""; products = []
    try:
        with open(DOUYIN_COOKIE_FILE) as f: cookie = f.read().strip()
        products = get_room_products(room_id, cookie)
    except: pass
    room_data = get_douyin_room(room_id, cookie) if cookie else {}
    return {"room_id": room_id, "recommendations": recommend_products(room_data, products)}

@router.get("/abtest/design")
async def ab_test_design(_user: User = Depends(require_auth)):
    from backend.services.smart_analysis import design_ab_test, simulate_ab_results
    return {"design": design_ab_test(), "simulation": simulate_ab_results()}

@router.get("/room/{room_id}/wordcloud")
async def get_wordcloud(room_id: str, _user: User = Depends(require_auth)):
    from backend.services.smart_analysis import generate_wordcloud_data
    return {"room_id": room_id, "words": generate_wordcloud_data(room_id)}

@router.get("/room/{room_id}/comments")
async def get_realtime_comments(room_id: str, _user: User = Depends(require_auth)):
    """Get real-time WebSocket comments for a room."""
    try:
        from crawl_framework.ws_realtime_service import get_recent_comments, start_ws_service
        # Auto-start WebSocket service if not running
        start_ws_service(room_id)
        return {"room_id": room_id, "comments": get_recent_comments(50)}
    except Exception as e:
        return {"room_id": room_id, "comments": [], "error": str(e)}

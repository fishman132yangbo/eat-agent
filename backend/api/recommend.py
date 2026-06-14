from fastapi import APIRouter, HTTPException
from models import RecommendRequest, RecommendationResponse, Restaurant
from services.llm import llm_service
from services.map import map_service
from services.ranking import ranking_service
from utils.redis_client import redis_client
from datetime import datetime

router = APIRouter()


@router.post("/recommend", response_model=RecommendationResponse)
async def recommend(request: RecommendRequest):
    """
    推荐接口 - 根据关键词推荐餐厅（主要用于转盘）
    """
    # 搜索附近餐厅
    restaurants = await map_service.search_nearby_restaurants(
        request.lat,
        request.lng,
        keyword=request.keyword if request.keyword != "随便" else "餐厅"
    )

    if not restaurants:
        raise HTTPException(status_code=404, detail=f"附近没有找到{request.keyword}餐厅")

    # 获取 session
    session = redis_client.get_session(request.session_id) or {
        "session_id": request.session_id,
        "user_location": {"lat": request.lat, "lng": request.lng},
        "excluded_restaurant_ids": [],
        "timestamp": datetime.now().isoformat()
    }

    # 合并排除列表
    exclude_ids = list(set(session.get("excluded_restaurant_ids", []) + (request.exclude_ids or [])))

    # 排序
    sorted_restaurants = ranking_service.rank_restaurants(
        restaurants,
        request.lat,
        request.lng,
        exclude_ids
    )

    if not sorted_restaurants:
        # 所有餐厅都推荐过了，清空排除列表
        session["excluded_restaurant_ids"] = []
        sorted_restaurants = ranking_service.rank_restaurants(
            restaurants,
            request.lat,
            request.lng,
            []
        )

    if not sorted_restaurants:
        raise HTTPException(status_code=404, detail="没有找到合适的餐厅")

    # 取第一个推荐
    top_restaurant = sorted_restaurants[0]

    # 生成推荐理由
    reason = llm_service.generate_reason(
        top_restaurant["name"],
        top_restaurant["rating"],
        top_restaurant["distance"]
    )

    # 更新 session
    session["last_keyword"] = request.keyword
    session["excluded_restaurant_ids"].append(top_restaurant["id"])
    session["timestamp"] = datetime.now().isoformat()
    redis_client.set_session(request.session_id, session)

    # 返回推荐结果
    restaurant = Restaurant(
        id=top_restaurant["id"],
        name=top_restaurant["name"],
        distance=top_restaurant["distance"],
        rating=top_restaurant["rating"],
        address=top_restaurant["address"],
        reason=reason,
        map_url=map_service.get_navigation_url(
            top_restaurant["location"]["lat"],
            top_restaurant["location"]["lng"],
            top_restaurant["name"]
        )
    )

    return RecommendationResponse(restaurant=restaurant)

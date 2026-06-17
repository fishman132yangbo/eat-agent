from fastapi import APIRouter, HTTPException
from models import RecommendRequest, RecommendationResponse, Restaurant
from services.llm import llm_service
from services.map import map_service
from services.ranking import ranking_service
from utils.session_manager import session_manager

router = APIRouter()


@router.post("/recommend", response_model=RecommendationResponse)
async def recommend(request: RecommendRequest):
    """
    推荐接口 - 根据关键词推荐餐厅

    流程：
    1. 搜索附近餐厅（高德地图 API）
    2. 获取/创建 session，自动刷新 TTL
    3. 检测 keyword 变化，决定是否清空排除列表
    4. 过滤已排除的餐厅
    5. 排序并选择最优推荐
    6. 生成推荐理由
    7. 更新 session（添加到排除列表）

    错误处理：
    - 404: 附近没有找到餐厅
    - 404: 所有餐厅都被排除（告知用户换个类型）
    """
    # 1. 搜索附近餐厅
    restaurants = await map_service.search_nearby_restaurants(
        request.lat,
        request.lng,
        keyword=request.keyword if request.keyword != "随便" else "餐厅"
    )

    if not restaurants:
        raise HTTPException(
            status_code=404,
            detail=f"附近没有找到{request.keyword}餐厅 😢"
        )

    # 2. 获取/创建 session（自动刷新 TTL）
    session = session_manager.get_or_create_session(
        session_id=request.session_id,
        user_id=request.user_id or "anonymous",  # 如果没有 user_id，使用匿名
        conversation_id=request.conversation_id or "default",
        location={"lat": request.lat, "lng": request.lng}
    )
    session_id = session["session_id"]

    # 3. 更新 keyword（如果变化，自动清空排除列表）
    old_keyword = session.get("last_keyword")
    keyword_changed = old_keyword and old_keyword != request.keyword

    if request.keyword:
        session = session_manager.update_keyword(
            session_id=session_id,
            new_keyword=request.keyword,
            clear_excluded_on_change=True  # keyword 变化时清空排除列表
        )

    # 4. 获取排除列表
    excluded_ids = session.get("excluded_restaurant_ids", [])

    # 5. 排序并过滤
    sorted_restaurants = ranking_service.rank_restaurants(
        restaurants,
        request.lat,
        request.lng,
        excluded_ids
    )

    # 6. 检查是否所有餐厅都被排除
    if not sorted_restaurants:
        # 根据是否换了 keyword 给出不同的提示
        if keyword_changed:
            # 刚换了类型还没有推荐，说明搜索结果为空
            raise HTTPException(
                status_code=404,
                detail=f"附近没有找到{request.keyword}餐厅 😢"
            )
        else:
            # 同一类型的餐厅都推荐完了
            raise HTTPException(
                status_code=404,
                detail=f"附近的{request.keyword}都推荐过啦，要不换个类型试试？ 🤔"
            )

    # 7. 取第一个推荐
    top_restaurant = sorted_restaurants[0]

    # 8. 生成推荐理由
    reason = llm_service.generate_reason(
        top_restaurant["name"],
        top_restaurant["rating"],
        top_restaurant["distance"]
    )

    # 9. 更新 session（添加到排除列表）
    session_manager.add_excluded_restaurant(
        session_id=session_id,
        restaurant_id=top_restaurant["id"]
    )

    # 10. 返回推荐结果
    restaurant = Restaurant(
        id=top_restaurant["id"],
        name=top_restaurant["name"],
        distance=top_restaurant["distance"],
        rating=top_restaurant["rating"],
        address=top_restaurant["address"],
        reason=reason,
        location=top_restaurant["location"],
        map_url=map_service.get_navigation_url(
            top_restaurant["location"]["lat"],
            top_restaurant["location"]["lng"],
            top_restaurant["name"]
        )
    )

    return RecommendationResponse(
        restaurant=restaurant,
        session_id=session_id  # 返回 session_id 供客户端后续使用
    )

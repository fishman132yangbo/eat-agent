from fastapi import APIRouter, HTTPException
from models import ChatRequest, ChatResponse, Restaurant
from services.llm import llm_service
from services.map import map_service
from services.ranking import ranking_service
from utils.redis_client import redis_client
from datetime import datetime

router = APIRouter()


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """
    聊天接口 - 处理用户对话消息
    """
    # 检查是否有定位信息
    if not request.lat or not request.lng:
        # 尝试从 session 获取定位
        session = redis_client.get_session(request.session_id)
        if session and session.get("user_location"):
            request.lat = session["user_location"]["lat"]
            request.lng = session["user_location"]["lng"]
        else:
            # 需要获取定位
            return ChatResponse(
                type="question",
                data={
                    "message": "需要获取你的位置才能推荐附近餐厅哦～",
                    "actions": [
                        {"type": "location", "label": "点击授权定位"}
                    ]
                }
            )

    # 使用 LLM 提取意图和关键词
    llm_result = llm_service.extract_keyword(request.message)
    intent = llm_result.get("intent")
    keyword = llm_result.get("keyword")

    # 获取 session
    session = redis_client.get_session(request.session_id) or {
        "session_id": request.session_id,
        "user_location": {"lat": request.lat, "lng": request.lng},
        "excluded_restaurant_ids": [],
        "timestamp": datetime.now().isoformat()
    }

    # 更新定位
    session["user_location"] = {"lat": request.lat, "lng": request.lng}

    # 处理不同意图
    if intent == "change":
        # 换一个推荐
        keyword = session.get("last_keyword", "餐厅")
    elif intent == "unknown" or not keyword:
        # 意图不明确，引导用户
        return ChatResponse(
            type="question",
            data={
                "message": "今天想吃什么类型的呢？你也可以点击下方 🎰 试试手气 随机决定哦～",
                "actions": [
                    {"type": "wheel", "label": "🎰 试试手气"}
                ]
            }
        )

    # 搜索附近餐厅
    restaurants = await map_service.search_nearby_restaurants(
        request.lat,
        request.lng,
        keyword=keyword
    )

    if not restaurants:
        return ChatResponse(
            type="question",
            data={
                "message": f"附近没有找到{keyword}餐厅，换个类型试试？",
                "actions": [
                    {"type": "wheel", "label": "🎰 试试手气"}
                ]
            }
        )

    # 排序并排除已推荐的
    exclude_ids = session.get("excluded_restaurant_ids", [])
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

    # 取第一个推荐
    top_restaurant = sorted_restaurants[0]

    # 生成推荐理由
    reason = llm_service.generate_reason(
        top_restaurant["name"],
        top_restaurant["rating"],
        top_restaurant["distance"]
    )

    # 更新 session
    session["last_keyword"] = keyword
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

    return ChatResponse(
        type="recommendation",
        data={"restaurant": restaurant.model_dump()}
    )

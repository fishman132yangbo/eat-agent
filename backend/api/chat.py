"""
对话接口
根据 PRD v2.0 第七.2节、第七.3节实现
"""
from fastapi import APIRouter, HTTPException, Depends
from typing import Optional
from datetime import datetime

from models.conversation import (
    ChatRequest,
    ChatResponse,
    RestaurantInfo,
    ActionButton,
    IntentAnalysis
)
from models.user import User
from services.llm import llm_service
from services.conflict_handler import conflict_handler
from services.map import map_service
from services.ranking import ranking_service
from utils.redis_client import redis_client
from utils.database import get_database
from api.user import get_current_user_document, build_user_model_from_document

router = APIRouter()

RANDOM_WHEEL_TRIGGER_PHRASES = (
    "随便",
    "不知道吃啥",
    "不知道吃什么",
    "帮我随机",
    "随机一下",
    "试试手气",
)


def should_offer_random_wheel(message: str, intent: str, keyword: Optional[str]) -> bool:
    """仅在明确随机诉求或模糊决策无关键词时展示转盘。"""
    normalized_message = (message or "").replace(" ", "")

    if any(phrase in normalized_message for phrase in RANDOM_WHEEL_TRIGGER_PHRASES):
        return True

    return intent == "recommendation" and not keyword


def get_cached_session(conversation_id: str) -> Optional[dict]:
    """Redis 不可用时降级为空 session，避免接口直接失败。"""
    try:
        return redis_client.get_session(conversation_id)
    except Exception:
        return None


def persist_session(conversation_id: str, session: dict) -> None:
    """Redis 不可用时跳过持久化，保持接口可响应。"""
    try:
        redis_client.set_session(conversation_id, session)
    except Exception:
        return


@router.post("/chat", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    current_user_doc: dict = Depends(get_current_user_document),
    db=Depends(get_database)
):
    """
    聊天接口 - 处理用户对话消息
    整合意图识别和偏好冲突处理
    """
    current_user = build_user_model_from_document(current_user_doc)
    user_id = str(current_user_doc.get("_id", ""))

    # 1. 检查定位信息
    location = request.location
    if not location or not location.get("lat") or not location.get("lng"):
        # 尝试从 session 获取
        session = get_cached_session(request.conversation_id)
        if session and session.get("user_location"):
            location = session["user_location"]
        else:
            # 需要获取定位
            return ChatResponse(
                type="question",
                message="需要获取你的位置才能推荐附近餐厅哦～",
                actions=[
                    ActionButton(
                        label="点击授权定位",
                        action="request_location",
                        value=None
                    )
                ]
            )

    lat = location["lat"]
    lng = location["lng"]

    # 2. 使用 LLM 进行意图识别（传入用户画像）
    intent_analysis = await llm_service.analyze_intent(
        user_message=request.message,
        user=current_user
    )

    # 3. 检查偏好冲突
    conflict_result = conflict_handler.check_conflict(current_user, intent_analysis)
    if conflict_result:
        # 有冲突需要确认，返回澄清对话
        # 保存对话消息（用户消息 + 机器人澄清）
        await save_conversation_message(
            db=db,
            conversation_id=request.conversation_id,
            role="user",
            content=request.message,
            intent=intent_analysis.intent
        )
        await save_conversation_message(
            db=db,
            conversation_id=request.conversation_id,
            role="assistant",
            content=conflict_result["message"],
            intent="clarification"
        )

        return ChatResponse(
            type=conflict_result["type"],
            message=conflict_result["message"],
            actions=conflict_result["actions"],
            intent="clarification"
        )

    # 4. 处理不同意图
    intent = intent_analysis.intent
    keyword = intent_analysis.keyword

    # 获取或创建 session
    session = get_cached_session(request.conversation_id) or {
        "session_id": request.conversation_id,
        "user_id": user_id,
        "conversation_id": request.conversation_id,
        "user_location": location,
        "last_keyword": None,
        "excluded_restaurant_ids": [],
        "created_at": datetime.now().isoformat(),
        "expires_at": datetime.now().isoformat()
    }

    # 更新定位
    session["user_location"] = location

    # 4.1 问候寒暄
    if intent == "chat":
        response_message = await generate_chat_response(
            user=current_user,
            message=request.message,
            tone=intent_analysis.response_tone
        )

        await save_conversation_message(
            db=db,
            conversation_id=request.conversation_id,
            role="user",
            content=request.message,
            intent=intent
        )
        await save_conversation_message(
            db=db,
            conversation_id=request.conversation_id,
            role="assistant",
            content=response_message,
            intent=intent
        )

        return ChatResponse(
            type="chat",
            message=response_message,
            intent=intent
        )

    # 4.2 状态更新
    if intent == "status_update":
        # TODO: 实现状态更新逻辑（Week 2）
        response_message = "收到！接下来多久呢？"
        actions = [
            ActionButton(label="1周", action="set_duration", value="7"),
            ActionButton(label="2周", action="set_duration", value="14"),
            ActionButton(label="1个月", action="set_duration", value="30"),
            ActionButton(label="长期", action="set_duration", value="90")
        ]

        await save_conversation_message(
            db=db,
            conversation_id=request.conversation_id,
            role="user",
            content=request.message,
            intent=intent
        )

        return ChatResponse(
            type="question",
            message=response_message,
            actions=actions,
            intent=intent
        )

    # 4.3 偏好设置
    if intent == "preference_update":
        # TODO: 实现偏好更新逻辑（Week 2）
        response_message = "好的，已记住！以后不推荐辣的啦 👌"

        await save_conversation_message(
            db=db,
            conversation_id=request.conversation_id,
            role="user",
            content=request.message,
            intent=intent
        )
        await save_conversation_message(
            db=db,
            conversation_id=request.conversation_id,
            role="assistant",
            content=response_message,
            intent=intent
        )

        return ChatResponse(
            type="chat",
            message=response_message,
            intent=intent
        )

    # 4.4 换一个推荐
    if intent == "change":
        keyword = session.get("last_keyword")
        if not keyword:
            # 没有上次推荐记录
            response_message = "告诉我一个具体类型吧，比如火锅、日料、烧烤。"
            actions = []

            await save_conversation_message(
                db=db,
                conversation_id=request.conversation_id,
                role="user",
                content=request.message,
                intent=intent
            )

            return ChatResponse(
                type="question",
                message=response_message,
                actions=actions,
                intent=intent
            )

    # 4.5 明确推荐请求
    if intent == "recommendation" and not keyword and not intent_analysis.is_explicit_request:
        # 模糊请求，需要澄清
        last_recommendation = session.get("last_keyword")
        if last_recommendation:
            # 上下文感知：已经推荐过
            response_message = f"刚给你推荐了{last_recommendation}呀 🍲\n是想换一家，还是想换个类型？"
            actions = [
                ActionButton(label=f"换一家{last_recommendation}", action="change_same", value=last_recommendation),
                ActionButton(label="换个类型", action="change_category", value=None)
            ]
        else:
            # 首次推荐，引导用户
            response_message = "今天想吃什么类型的呢？"
            actions = []
            if should_offer_random_wheel(request.message, intent, keyword):
                response_message += " 也可以试试手气。"
                actions = [
                    ActionButton(label="🎰 试试手气", action="random_wheel", value=None)
                ]

        await save_conversation_message(
            db=db,
            conversation_id=request.conversation_id,
            role="user",
            content=request.message,
            intent=intent
        )

        return ChatResponse(
            type="question",
            message=response_message,
            actions=actions,
            intent=intent
        )

    # 4.6 执行推荐
    if not keyword:
        # 仍然没有关键词，无法推荐
        response_message = "今天想吃什么类型的呢？"
        actions = []
        if should_offer_random_wheel(request.message, intent, keyword):
            response_message += " 也可以试试手气。"
            actions = [
                ActionButton(label="🎰 试试手气", action="random_wheel", value=None)
            ]

        return ChatResponse(
            type="question",
            message=response_message,
            actions=actions,
            intent=intent
        )

    # 检查 keyword 是否变化（如果变化则清空排除列表）
    if session.get("last_keyword") != keyword:
        session["excluded_restaurant_ids"] = []
        session["last_keyword"] = keyword

    # 搜索附近餐厅
    restaurants = await map_service.search_nearby_restaurants(
        lat=lat,
        lng=lng,
        keyword=keyword
    )

    if not restaurants:
        response_message = f"附近没有找到{keyword}餐厅，换个类型试试？"
        actions = []

        await save_conversation_message(
            db=db,
            conversation_id=request.conversation_id,
            role="user",
            content=request.message,
            intent=intent
        )

        return ChatResponse(
            type="question",
            message=response_message,
            actions=actions,
            intent=intent
        )

    # 排序并排除已推荐的
    exclude_ids = session.get("excluded_restaurant_ids", [])
    sorted_restaurants = ranking_service.rank_restaurants(
        restaurants=restaurants,
        lat=lat,
        lng=lng,
        exclude_ids=exclude_ids
    )

    if not sorted_restaurants:
        # 所有餐厅都推荐过了
        response_message = f"附近的{keyword}都推荐过啦，要不换个类型试试？"
        actions = [
            ActionButton(label="换个类型", action="change_category", value=None)
        ]

        await save_conversation_message(
            db=db,
            conversation_id=request.conversation_id,
            role="user",
            content=request.message,
            intent=intent
        )

        return ChatResponse(
            type="question",
            message=response_message,
            actions=actions,
            intent=intent
        )

    # 取第一个推荐
    top_restaurant = sorted_restaurants[0]

    # 生成推荐理由
    reason = llm_service.generate_reason(
        restaurant_name=top_restaurant["name"],
        rating=top_restaurant["rating"],
        distance=top_restaurant["distance"]
    )

    # 更新 session
    session["excluded_restaurant_ids"].append(top_restaurant["id"])
    session["last_keyword"] = keyword
    persist_session(request.conversation_id, session)

    # 构造餐厅信息
    restaurant = RestaurantInfo(
        id=top_restaurant["id"],
        name=top_restaurant["name"],
        distance=top_restaurant["distance"],
        rating=top_restaurant["rating"],
        address=top_restaurant["address"],
        reason=reason,
        location=top_restaurant["location"],
        map_url=map_service.get_navigation_url(
            lat=top_restaurant["location"]["lat"],
            lng=top_restaurant["location"]["lng"],
            name=top_restaurant["name"]
        )
    )

    # 保存对话消息
    await save_conversation_message(
        db=db,
        conversation_id=request.conversation_id,
        role="user",
        content=request.message,
        intent=intent
    )
    await save_conversation_message(
        db=db,
        conversation_id=request.conversation_id,
        role="assistant",
        content=f"为你推荐：{restaurant.name}",
        intent="recommendation",
        restaurant_id=restaurant.id
    )

    return ChatResponse(
        type="recommendation",
        message=f"为你推荐：{restaurant.name} 🍴",
        restaurant=restaurant,
        intent=intent
    )


async def generate_chat_response(
    user: User,
    message: str,
    tone: str = "casual"
) -> str:
    """生成对话响应"""
    # 根据 tone 生成不同风格的回复
    if "你好" in message or "hi" in message.lower():
        greeting = f"{get_time_greeting()}，{user.nickname}！今天想吃点什么呀？😊"
        return greeting
    elif "加班" in message or "累" in message:
        return "辛苦啦！要不吃点好的犒劳自己？🍜"
    elif "谢谢" in message:
        return "不客气呀！有什么需要随时找我 😊"
    else:
        return "今天想吃点什么呢？😊"


def get_time_greeting() -> str:
    """根据时间返回问候语"""
    hour = datetime.now().hour
    if 5 <= hour < 12:
        return "早上好"
    elif 12 <= hour < 18:
        return "下午好"
    else:
        return "晚上好"


async def save_conversation_message(
    db,
    conversation_id: str,
    role: str,
    content: str,
    intent: Optional[str] = None,
    restaurant_id: Optional[str] = None
):
    """保存对话消息到 MongoDB"""
    conversations = db["conversations"]

    # 查找对话
    conversation = await conversations.find_one({"conversation_id": conversation_id})

    if not conversation:
        # 创建新对话
        conversation = {
            "conversation_id": conversation_id,
            "user_id": None,  # TODO: 从 session 获取
            "messages": [],
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow()
        }

    # 添加消息
    message = {
        "role": role,
        "content": content,
        "timestamp": datetime.utcnow(),
        "intent": intent
    }

    if restaurant_id:
        message["restaurant_id"] = restaurant_id

    conversation["messages"].append(message)
    conversation["updated_at"] = datetime.utcnow()

    # 更新数据库
    await conversations.update_one(
        {"conversation_id": conversation_id},
        {"$set": conversation},
        upsert=True
    )

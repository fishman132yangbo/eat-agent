"""
MongoDB 连接和 ODM 模型定义
使用 Motor (异步 MongoDB 驱动) + Beanie (异步 ODM)
"""
from motor.motor_asyncio import AsyncIOMotorClient
from beanie import Document, init_beanie
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


# ============ MongoDB 连接管理 ============

class MongoDB:
    client: Optional[AsyncIOMotorClient] = None

    @classmethod
    async def connect(cls, uri: str, database: str):
        """连接 MongoDB 并初始化 Beanie ODM"""
        cls.client = AsyncIOMotorClient(uri)

        # 初始化 Beanie
        await init_beanie(
            database=cls.client[database],
            document_models=[
                User,
                Conversation,
                RecommendationHistory
            ]
        )
        print(f"✅ MongoDB 已连接: {database}")

    @classmethod
    async def close(cls):
        """关闭 MongoDB 连接"""
        if cls.client:
            cls.client.close()
            print("✅ MongoDB 连接已关闭")


# ============ Document Models ============

class TastePreferences(BaseModel):
    """口味偏好（永久偏好）"""
    favorite_categories: List[str] = Field(default_factory=list)
    avoid_categories: List[str] = Field(default_factory=list)
    spicy_level: str = "medium"  # none, mild, medium, hot, extra_hot
    price_range: List[int] = Field(default_factory=lambda: [30, 100])
    distance_tolerance: int = 2000  # 米


class CurrentStatus(BaseModel):
    """临时状态（健康目标等）"""
    health_goal: Optional[str] = None  # 减肥, 增肌, 养生
    diet_restriction: List[str] = Field(default_factory=list)
    expires_at: Optional[datetime] = None
    note: Optional[str] = None


class ConflictingRequest(BaseModel):
    """偏好冲突请求记录"""
    requested_value: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    context: str  # 用户原始输入


class PreferenceConflict(BaseModel):
    """偏好冲突追踪"""
    field: str  # spicy_level, avoid_categories, etc.
    original_value: str
    conflicting_requests: List[ConflictingRequest] = Field(default_factory=list)
    conflict_count: int = 0
    last_conflict_at: Optional[datetime] = None


class UserStats(BaseModel):
    """用户统计数据"""
    total_recommendations: int = 0
    accepted_count: int = 0
    acceptance_rate: float = 0.0
    most_visited_category: str = ""


class User(Document):
    """用户集合（users）"""
    openid: str = Field(unique=True, index=True)
    nickname: str
    avatar: str = ""

    # 永久偏好
    taste_preferences: TastePreferences = Field(default_factory=TastePreferences)

    # 临时状态
    current_status: CurrentStatus = Field(default_factory=CurrentStatus)

    # 偏好冲突追踪
    preference_conflicts: List[PreferenceConflict] = Field(default_factory=list)

    # 统计数据
    stats: UserStats = Field(default_factory=UserStats)

    # 时间戳
    created_at: datetime = Field(default_factory=datetime.utcnow)
    last_active_at: datetime = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "users"
        indexes = [
            "openid",
            "last_active_at"
        ]


class Message(BaseModel):
    """对话消息"""
    role: str  # user, assistant
    content: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    intent: Optional[str] = None  # recommendation, change, chat, etc.
    restaurant_id: Optional[str] = None  # 如果是推荐消息


class Conversation(Document):
    """对话集合（conversations）"""
    conversation_id: str = Field(unique=True, index=True)
    user_id: str  # User._id 的引用
    messages: List[Message] = Field(default_factory=list)

    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "conversations"
        indexes = [
            "conversation_id",
            "user_id",
            "updated_at"
        ]


class RecommendationHistory(Document):
    """推荐历史集合（recommendation_history）"""
    user_id: str  # User._id 的引用
    restaurant_id: str
    restaurant_name: str
    category: str

    # 地理位置
    location: dict = Field(default_factory=dict)  # {lat: float, lng: float}

    # 反馈
    rating_given: Optional[int] = None  # 1-5 星
    feedback: Optional[str] = None
    visited: bool = False

    # 推荐场景
    occasion: Optional[str] = None  # 工作日午餐, 周末晚餐, etc.

    # 时间戳
    recommended_at: datetime = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "recommendation_history"
        indexes = [
            "user_id",
            "restaurant_id",
            "recommended_at"
        ]


# ============ 便捷导入 ============

async def get_db():
    """依赖注入：获取数据库连接（用于 FastAPI Depends）"""
    if not MongoDB.client:
        raise RuntimeError("MongoDB 未连接，请先调用 MongoDB.connect()")
    return MongoDB.client

__all__ = [
    "MongoDB",
    "User",
    "TastePreferences",
    "CurrentStatus",
    "PreferenceConflict",
    "Conversation",
    "Message",
    "RecommendationHistory",
    "get_db"
]

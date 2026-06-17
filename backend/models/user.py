from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field
from bson import ObjectId


class PyObjectId(ObjectId):
    """自定义 ObjectId 类型用于 Pydantic"""
    @classmethod
    def __get_validators__(cls):
        yield cls.validate

    @classmethod
    def validate(cls, v):
        if not ObjectId.is_valid(v):
            raise ValueError("Invalid ObjectId")
        return ObjectId(v)

    @classmethod
    def __get_pydantic_json_schema__(cls, field_schema):
        field_schema.update(type="string")


class TastePreferences(BaseModel):
    """口味偏好（永久）"""
    favorite_categories: List[str] = Field(default_factory=list, description="喜欢的类型")
    avoid_categories: List[str] = Field(default_factory=list, description="不喜欢的类型")
    spicy_level: str = Field(default="medium", description="辣度偏好: none/mild/medium/hot/extra_hot")
    price_range: List[int] = Field(default=[30, 100], description="价格区间")
    distance_tolerance: int = Field(default=2000, description="愿意走的距离（米）")


class CurrentStatus(BaseModel):
    """临时状态"""
    health_goal: Optional[str] = Field(default=None, description="健康目标: 减肥/增肌/养生")
    diet_restriction: List[str] = Field(default_factory=list, description="饮食限制")
    expires_at: Optional[datetime] = Field(default=None, description="过期时间")
    note: str = Field(default="", description="用户备注")


class ConflictingRequest(BaseModel):
    """冲突请求记录"""
    requested_value: str = Field(..., description="请求的值")
    timestamp: datetime = Field(default_factory=datetime.utcnow, description="时间戳")
    context: str = Field(default="", description="上下文")


class PreferenceConflict(BaseModel):
    """偏好冲突追踪"""
    field: str = Field(..., description="冲突字段")
    original_value: str = Field(..., description="原始值")
    conflicting_requests: List[ConflictingRequest] = Field(default_factory=list, description="冲突请求列表")
    conflict_count: int = Field(default=0, description="冲突次数")
    last_conflict_at: Optional[datetime] = Field(default=None, description="最后冲突时间")


class UserStats(BaseModel):
    """用户统计数据"""
    total_recommendations: int = Field(default=0, description="总推荐次数")
    accepted_count: int = Field(default=0, description="接受次数")
    acceptance_rate: float = Field(default=0.0, description="接受率")
    most_visited_category: str = Field(default="", description="最常访问的类型")


class User(BaseModel):
    """用户模型"""
    id: Optional[PyObjectId] = Field(alias="_id", default=None)
    openid: str = Field(..., description="微信 openid", unique=True)
    session_key: Optional[str] = Field(default=None, description="微信 session_key")
    nickname: str = Field(default="", description="昵称")
    avatar: str = Field(default="", description="头像")

    # 偏好和状态
    taste_preferences: TastePreferences = Field(default_factory=TastePreferences)
    current_status: CurrentStatus = Field(default_factory=CurrentStatus)
    preference_conflicts: List[PreferenceConflict] = Field(default_factory=list)

    # 统计数据
    stats: UserStats = Field(default_factory=UserStats)

    # 时间戳
    created_at: datetime = Field(default_factory=datetime.utcnow)
    last_active_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        populate_by_name = True
        arbitrary_types_allowed = True
        json_encoders = {ObjectId: str}
        json_schema_extra = {
            "example": {
                "openid": "oX1234567890abcdef",
                "nickname": "小明",
                "avatar": "https://example.com/avatar.jpg",
                "taste_preferences": {
                    "favorite_categories": ["火锅", "日料"],
                    "avoid_categories": ["西餐"],
                    "spicy_level": "medium",
                    "price_range": [30, 100],
                    "distance_tolerance": 2000
                }
            }
        }


class UserInDB(User):
    """数据库中的用户模型"""
    pass

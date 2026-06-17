"""
推荐会话相关的 Pydantic 模型（用于 API 请求/响应）
Redis Document 模型定义在 database/redis.py
"""
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


# ============ 会话创建 ============

class SessionCreate(BaseModel):
    """创建推荐会话的请求"""
    user_id: str
    conversation_id: str
    location: Optional[dict] = None  # {lat: float, lng: float}


class SessionResponse(BaseModel):
    """会话响应"""
    session_id: str
    user_id: str
    conversation_id: str
    last_keyword: Optional[str] = None
    excluded_restaurant_ids: List[str] = Field(default_factory=list)
    user_location: Optional[dict] = None
    created_at: str
    expires_at: str
    ttl_seconds: Optional[int] = None  # 剩余 TTL


# ============ 会话更新 ============

class SessionUpdateRequest(BaseModel):
    """更新会话的请求"""
    last_keyword: Optional[str] = None
    location: Optional[dict] = None
    add_excluded_id: Optional[str] = None  # 添加单个排除 ID
    clear_excluded: bool = False  # 是否清空排除列表


class SessionKeywordUpdate(BaseModel):
    """更新关键词的请求"""
    keyword: str
    clear_excluded: bool = True  # keyword 变化时是否清空排除列表


class SessionLocationUpdate(BaseModel):
    """更新位置的请求"""
    lat: float
    lng: float


# ============ 会话状态 ============

class SessionStatus(BaseModel):
    """会话状态"""
    session_id: str
    exists: bool
    is_expired: bool
    ttl_seconds: int
    excluded_count: int
    last_keyword: Optional[str] = None


# ============ 排除列表操作 ============

class ExcludeRestaurantRequest(BaseModel):
    """排除餐厅的请求"""
    restaurant_id: str


class ExcludeListResponse(BaseModel):
    """排除列表响应"""
    session_id: str
    excluded_restaurant_ids: List[str]
    total_count: int


# ============ 便捷导入 ============

__all__ = [
    "SessionCreate",
    "SessionResponse",
    "SessionUpdateRequest",
    "SessionKeywordUpdate",
    "SessionLocationUpdate",
    "SessionStatus",
    "ExcludeRestaurantRequest",
    "ExcludeListResponse"
]

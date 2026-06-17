"""
对话相关的 Pydantic 模型（用于 API 请求/响应）
MongoDB Document 模型定义在 database/mongodb.py
"""
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


# ============ 对话消息 ============

class MessageCreate(BaseModel):
    """创建消息的请求"""
    conversation_id: str
    message: str
    location: Optional[dict] = None  # {lat: float, lng: float}


class MessageResponse(BaseModel):
    """消息响应"""
    role: str  # user, assistant
    content: str
    timestamp: datetime
    intent: Optional[str] = None
    restaurant_id: Optional[str] = None


# ============ 对话 ============

class ConversationCreate(BaseModel):
    """创建对话的请求"""
    user_id: str


class ConversationResponse(BaseModel):
    """对话响应"""
    conversation_id: str
    user_id: str
    messages: List[MessageResponse]
    created_at: datetime
    updated_at: datetime


class ConversationDetail(BaseModel):
    """对话详情（包含完整消息历史）"""
    conversation_id: str
    user_id: str
    messages: List[MessageResponse]
    message_count: int
    created_at: datetime
    updated_at: datetime


# ============ 聊天相关 ============

class ChatRequest(BaseModel):
    """聊天请求"""
    conversation_id: str
    message: str
    location: Optional[dict] = None  # {lat: float, lng: float}


class RestaurantInfo(BaseModel):
    """餐厅信息"""
    id: str
    name: str
    distance: str
    rating: float
    address: str
    reason: str  # LLM 生成的推荐理由
    location: dict  # {lat: float, lng: float}
    map_url: str


class ActionButton(BaseModel):
    """对话动作按钮"""
    label: str
    action: str
    value: Optional[str] = None


class ChatResponse(BaseModel):
    """聊天响应"""
    type: str  # recommendation, question, chat, clarification
    message: str
    restaurant: Optional[RestaurantInfo] = None
    actions: List[ActionButton] = Field(default_factory=list)
    intent: Optional[str] = None


# ============ 意图识别 ============

class ConflictDetection(BaseModel):
    """偏好冲突检测"""
    has_conflict: bool = False
    conflict_type: Optional[str] = None  # explicit, implicit
    conflicting_field: Optional[str] = None  # spicy_level, avoid_categories
    original_value: Optional[str] = None
    requested_value: Optional[str] = None


class IntentAnalysis(BaseModel):
    """意图分析结果（LLM 返回）"""
    intent: str  # recommendation, change, chat, status_update, preference_update, clarification
    keyword: Optional[str] = None
    is_explicit_request: bool = False  # 是否明确请求推荐
    conflict_detected: ConflictDetection = Field(default_factory=ConflictDetection)
    emotion: str = "neutral"  # happy, tired, neutral
    response_tone: str = "casual"  # encouraging, casual, empathetic


# ============ 便捷导入 ============

__all__ = [
    "MessageCreate",
    "MessageResponse",
    "ConversationCreate",
    "ConversationResponse",
    "ConversationDetail",
    "ChatRequest",
    "ChatResponse",
    "RestaurantInfo",
    "ActionButton",
    "IntentAnalysis",
    "ConflictDetection"
]

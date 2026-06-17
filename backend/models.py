from pydantic import BaseModel
from typing import Optional, List


class ChatRequest(BaseModel):
    message: str
    session_id: str
    lat: Optional[float] = None
    lng: Optional[float] = None


class RecommendRequest(BaseModel):
    keyword: str
    lat: float
    lng: float
    session_id: Optional[str] = None  # 可选，如果没有则创建新 session
    user_id: Optional[str] = None  # 可选，用于创建 session
    conversation_id: Optional[str] = None  # 可选，用于关联对话
    exclude_ids: Optional[List[str]] = None  # 已废弃，保留向后兼容


class Restaurant(BaseModel):
    id: str
    name: str
    distance: str
    rating: float
    address: str
    reason: str
    map_url: str


class RecommendationResponse(BaseModel):
    restaurant: Restaurant
    session_id: str  # 返回 session_id 供客户端后续使用


class QuestionResponse(BaseModel):
    message: str
    actions: List[dict]


class ChatResponse(BaseModel):
    type: str  # "recommendation" or "question"
    data: dict


class Session(BaseModel):
    session_id: str
    user_location: Optional[dict] = None
    last_keyword: Optional[str] = None
    excluded_restaurant_ids: List[str] = []
    timestamp: str

"""
推荐相关的数据模型
"""
from pydantic import BaseModel
from typing import Optional, List


class LocationRequest(BaseModel):
    """位置信息"""
    lat: Optional[float] = None
    lng: Optional[float] = None


class RecommendRequest(BaseModel):
    """推荐请求"""
    keyword: str
    lat: float
    lng: float
    session_id: Optional[str] = None
    user_id: Optional[str] = None
    conversation_id: Optional[str] = None
    exclude_ids: Optional[List[str]] = None  # 已废弃，保留向后兼容


class Restaurant(BaseModel):
    """餐厅信息"""
    id: str
    name: str
    distance: str
    rating: float
    address: str
    reason: str
    map_url: str
    location: Optional[dict] = None  # {lat: float, lng: float}


class RecommendationResponse(BaseModel):
    """推荐响应"""
    restaurant: Restaurant
    session_id: str


class QuestionResponse(BaseModel):
    """问题响应（需要用户回答）"""
    message: str
    actions: List[dict]

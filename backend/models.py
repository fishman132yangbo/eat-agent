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
    session_id: str
    exclude_ids: Optional[List[str]] = None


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

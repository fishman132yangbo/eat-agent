"""
数据库模型包
"""
from .user import (
    User,
    UserInDB,
    TastePreferences,
    CurrentStatus,
    PreferenceConflict,
    ConflictingRequest,
    UserStats,
    PyObjectId
)

# Conversation models
from .conversation import (
    MessageCreate,
    MessageResponse,
    ConversationCreate,
    ConversationResponse,
    ConversationDetail,
    ChatRequest,
    ChatResponse,
    RestaurantInfo,
    ActionButton,
    IntentAnalysis,
    ConflictDetection
)

# Session models
from .session import (
    SessionCreate,
    SessionResponse,
    SessionUpdateRequest,
    SessionKeywordUpdate,
    SessionLocationUpdate,
    SessionStatus,
    ExcludeRestaurantRequest,
    ExcludeListResponse
)

# Recommend models
from .recommend import (
    LocationRequest,
    RecommendRequest,
    Restaurant,
    RecommendationResponse,
    QuestionResponse
)

__all__ = [
    # User
    "User",
    "UserInDB",
    "TastePreferences",
    "CurrentStatus",
    "PreferenceConflict",
    "ConflictingRequest",
    "UserStats",
    "PyObjectId",

    # Conversation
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
    "ConflictDetection",

    # Session
    "SessionCreate",
    "SessionResponse",
    "SessionUpdateRequest",
    "SessionKeywordUpdate",
    "SessionLocationUpdate",
    "SessionStatus",
    "ExcludeRestaurantRequest",
    "ExcludeListResponse",

    # Recommend
    "LocationRequest",
    "RecommendRequest",
    "Restaurant",
    "RecommendationResponse",
    "QuestionResponse"
]

"""
数据库和模型便捷导入
"""

# MongoDB
from .mongodb import (
    MongoDB,
    User,
    TastePreferences,
    CurrentStatus,
    PreferenceConflict,
    Conversation,
    Message,
    RecommendationHistory
)

# Redis
from .redis import (
    RedisConnection,
    RecommendationSession,
    RecommendationSessionManager
)

# 初始化
from .init import init_databases, close_databases

__all__ = [
    # MongoDB
    "MongoDB",
    "User",
    "TastePreferences",
    "CurrentStatus",
    "PreferenceConflict",
    "Conversation",
    "Message",
    "RecommendationHistory",

    # Redis
    "RedisConnection",
    "RecommendationSession",
    "RecommendationSessionManager",

    # Init
    "init_databases",
    "close_databases"
]

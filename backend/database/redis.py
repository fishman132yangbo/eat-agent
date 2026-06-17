"""
Redis 推荐会话模型和操作
用于存储临时推荐上下文（1小时 TTL）
"""
import redis
from typing import Optional, List
import json
from datetime import datetime, timedelta
from pydantic import BaseModel, Field


# ============ Redis 连接管理 ============

class RedisConnection:
    """Redis 连接单例"""
    client: Optional[redis.Redis] = None

    @classmethod
    def connect(cls, host: str = "localhost", port: int = 6379, db: int = 0):
        """连接 Redis"""
        cls.client = redis.Redis(
            host=host,
            port=port,
            db=db,
            decode_responses=True
        )
        # 测试连接
        cls.client.ping()
        print(f"✅ Redis 已连接: {host}:{port}/{db}")

    @classmethod
    def close(cls):
        """关闭 Redis 连接"""
        if cls.client:
            cls.client.close()
            print("✅ Redis 连接已关闭")


# ============ 推荐会话模型 ============

class RecommendationSession(BaseModel):
    """推荐会话（存储在 Redis，TTL=1小时）"""
    session_id: str
    user_id: str
    conversation_id: str

    # 推荐上下文
    last_keyword: Optional[str] = None
    excluded_restaurant_ids: List[str] = Field(default_factory=list)
    user_location: Optional[dict] = None  # {lat: float, lng: float}

    # 时间戳
    created_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())
    expires_at: str = Field(
        default_factory=lambda: (datetime.utcnow() + timedelta(hours=1)).isoformat()
    )

    @property
    def redis_key(self) -> str:
        """Redis key"""
        return f"session:{self.session_id}"


# ============ Redis 会话操作类 ============

class RecommendationSessionManager:
    """推荐会话管理器"""

    TTL = 3600  # 1 小时

    def __init__(self, redis_client: redis.Redis = None):
        self.redis = redis_client or RedisConnection.client
        if not self.redis:
            raise RuntimeError("Redis 未连接，请先调用 RedisConnection.connect()")

    # ============ CRUD 操作 ============

    def create_session(self, session: RecommendationSession) -> RecommendationSession:
        """创建新会话"""
        self.redis.setex(
            session.redis_key,
            self.TTL,
            session.model_dump_json()
        )
        return session

    def get_session(self, session_id: str) -> Optional[RecommendationSession]:
        """获取会话"""
        data = self.redis.get(f"session:{session_id}")
        if data:
            return RecommendationSession.model_validate_json(data)
        return None

    def update_session(
        self,
        session_id: str,
        **updates
    ) -> Optional[RecommendationSession]:
        """更新会话并刷新 TTL"""
        session = self.get_session(session_id)
        if not session:
            return None

        # 更新字段
        for key, value in updates.items():
            if hasattr(session, key):
                setattr(session, key, value)

        # 刷新过期时间
        session.expires_at = (datetime.utcnow() + timedelta(hours=1)).isoformat()

        # 保存并刷新 TTL
        self.redis.setex(
            session.redis_key,
            self.TTL,
            session.model_dump_json()
        )
        return session

    def delete_session(self, session_id: str) -> bool:
        """删除会话"""
        deleted = self.redis.delete(f"session:{session_id}")
        return deleted > 0

    def refresh_ttl(self, session_id: str) -> bool:
        """刷新会话 TTL（延长1小时）"""
        session = self.get_session(session_id)
        if not session:
            return False

        session.expires_at = (datetime.utcnow() + timedelta(hours=1)).isoformat()
        self.redis.setex(
            session.redis_key,
            self.TTL,
            session.model_dump_json()
        )
        return True

    # ============ 推荐上下文操作 ============

    def add_excluded_restaurant(self, session_id: str, restaurant_id: str) -> bool:
        """添加餐厅到排除列表"""
        session = self.get_session(session_id)
        if not session:
            return False

        if restaurant_id not in session.excluded_restaurant_ids:
            session.excluded_restaurant_ids.append(restaurant_id)

        # 刷新 TTL
        session.expires_at = (datetime.utcnow() + timedelta(hours=1)).isoformat()
        self.redis.setex(
            session.redis_key,
            self.TTL,
            session.model_dump_json()
        )
        return True

    def clear_excluded_restaurants(self, session_id: str) -> bool:
        """清空排除列表（keyword 变化时）"""
        return self.update_session(
            session_id,
            excluded_restaurant_ids=[]
        ) is not None

    def update_keyword(
        self,
        session_id: str,
        new_keyword: str,
        clear_excluded: bool = True
    ) -> Optional[RecommendationSession]:
        """
        更新关键词
        如果 keyword 变化，根据 clear_excluded 参数决定是否清空排除列表
        """
        session = self.get_session(session_id)
        if not session:
            return None

        # 检测 keyword 是否变化
        keyword_changed = session.last_keyword != new_keyword

        updates = {"last_keyword": new_keyword}

        # 如果 keyword 变化且需要清空排除列表
        if keyword_changed and clear_excluded:
            updates["excluded_restaurant_ids"] = []

        return self.update_session(session_id, **updates)

    def update_location(
        self,
        session_id: str,
        lat: float,
        lng: float
    ) -> Optional[RecommendationSession]:
        """更新用户位置"""
        return self.update_session(
            session_id,
            user_location={"lat": lat, "lng": lng}
        )

    # ============ 会话检查 ============

    def is_expired(self, session_id: str) -> bool:
        """检查会话是否过期"""
        ttl = self.redis.ttl(f"session:{session_id}")
        return ttl <= 0

    def get_ttl(self, session_id: str) -> int:
        """获取剩余 TTL（秒）"""
        return self.redis.ttl(f"session:{session_id}")


# ============ 便捷导入 ============

__all__ = [
    "RedisConnection",
    "RecommendationSession",
    "RecommendationSessionManager"
]

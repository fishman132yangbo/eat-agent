import redis
from typing import Optional
import json
from config import settings


class RedisClient:
    def __init__(self):
        self.client = redis.Redis(
            host=settings.redis_host,
            port=settings.redis_port,
            db=settings.redis_db,
            decode_responses=True
        )

    def get_session(self, session_id: str) -> Optional[dict]:
        """获取会话数据"""
        data = self.client.get(f"session:{session_id}")
        if data:
            return json.loads(data)
        return None

    def set_session(self, session_id: str, session_data: dict, ttl: int = None):
        """设置会话数据"""
        ttl = ttl or settings.session_ttl
        self.client.setex(
            f"session:{session_id}",
            ttl,
            json.dumps(session_data)
        )

    def update_session(self, session_id: str, updates: dict):
        """更新会话数据"""
        session = self.get_session(session_id)
        if session:
            session.update(updates)
            self.set_session(session_id, session)
        else:
            self.set_session(session_id, updates)

    def delete_session(self, session_id: str):
        """删除会话数据"""
        self.client.delete(f"session:{session_id}")


redis_client = RedisClient()

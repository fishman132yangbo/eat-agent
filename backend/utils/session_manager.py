"""
推荐会话管理器 - 管理 RecommendationSession 的完整生命周期

职责：
1. Session 创建、获取、更新、删除
2. TTL 自动刷新（每次交互）
3. keyword 变化检测与排除列表管理
4. 排除列表操作（添加、清空）
5. Session 状态检查
"""
from typing import Optional, Dict, List
from datetime import datetime, timedelta
from utils.redis_client import redis_client
from config import settings
import uuid


class SessionManager:
    """推荐会话管理器"""

    def __init__(self):
        self.redis = redis_client
        self.ttl = settings.session_ttl  # 1 小时

    # ============ Session 创建与获取 ============

    def create_session(
        self,
        user_id: str,
        conversation_id: str,
        location: Optional[Dict[str, float]] = None
    ) -> Dict:
        """
        创建新的推荐会话

        Args:
            user_id: 用户 ID
            conversation_id: 关联的对话 ID
            location: 用户位置 {lat, lng}

        Returns:
            session_data: 完整的 session 数据
        """
        session_id = self._generate_session_id()
        now = datetime.now()

        session_data = {
            "session_id": session_id,
            "user_id": user_id,
            "conversation_id": conversation_id,
            "last_keyword": None,
            "excluded_restaurant_ids": [],
            "user_location": location or {},
            "created_at": now.isoformat(),
            "expires_at": (now + timedelta(seconds=self.ttl)).isoformat()
        }

        self.redis.set_session(session_id, session_data, ttl=self.ttl)
        return session_data

    def get_session(self, session_id: str, auto_refresh: bool = True) -> Optional[Dict]:
        """
        获取会话数据

        Args:
            session_id: 会话 ID
            auto_refresh: 是否自动刷新 TTL（默认 True）

        Returns:
            session_data 或 None（如果不存在或过期）
        """
        session = self.redis.get_session(session_id)

        if session and auto_refresh:
            # 每次交互刷新 TTL
            self._refresh_session(session_id, session)

        return session

    def get_or_create_session(
        self,
        session_id: Optional[str],
        user_id: str,
        conversation_id: str,
        location: Optional[Dict[str, float]] = None
    ) -> Dict:
        """
        获取已有 session 或创建新 session

        Args:
            session_id: 可选的 session_id
            user_id: 用户 ID
            conversation_id: 对话 ID
            location: 用户位置

        Returns:
            session_data
        """
        if session_id:
            session = self.get_session(session_id, auto_refresh=True)
            if session:
                # 更新位置（如果提供了新位置）
                if location:
                    session["user_location"] = location
                    self.redis.set_session(session_id, session, ttl=self.ttl)
                return session

        # session 不存在或已过期，创建新的
        return self.create_session(user_id, conversation_id, location)

    # ============ Keyword 管理 ============

    def update_keyword(
        self,
        session_id: str,
        new_keyword: str,
        clear_excluded_on_change: bool = True
    ) -> Dict:
        """
        更新关键词，并根据规则清空排除列表

        规则：
        - 如果 keyword 变化（从"火锅"改成"日料"），清空 excluded_restaurant_ids
        - 如果 keyword 相同，保留排除列表

        Args:
            session_id: 会话 ID
            new_keyword: 新关键词
            clear_excluded_on_change: keyword 变化时是否清空排除列表（默认 True）

        Returns:
            updated_session_data
        """
        session = self.get_session(session_id, auto_refresh=False)
        if not session:
            raise ValueError(f"Session {session_id} not found")

        old_keyword = session.get("last_keyword")
        keyword_changed = old_keyword and old_keyword != new_keyword

        # 更新 keyword
        session["last_keyword"] = new_keyword

        # keyword 变化时清空排除列表
        if keyword_changed and clear_excluded_on_change:
            session["excluded_restaurant_ids"] = []

        # 刷新 TTL
        self._refresh_session(session_id, session)

        return session

    # ============ 排除列表管理 ============

    def add_excluded_restaurant(
        self,
        session_id: str,
        restaurant_id: str
    ) -> Dict:
        """
        添加餐厅到排除列表

        Args:
            session_id: 会话 ID
            restaurant_id: 餐厅 ID

        Returns:
            updated_session_data
        """
        session = self.get_session(session_id, auto_refresh=False)
        if not session:
            raise ValueError(f"Session {session_id} not found")

        excluded_ids = session.get("excluded_restaurant_ids", [])

        # 去重添加
        if restaurant_id not in excluded_ids:
            excluded_ids.append(restaurant_id)
            session["excluded_restaurant_ids"] = excluded_ids

        # 刷新 TTL
        self._refresh_session(session_id, session)

        return session

    def clear_excluded_restaurants(self, session_id: str) -> Dict:
        """
        清空排除列表

        Args:
            session_id: 会话 ID

        Returns:
            updated_session_data
        """
        session = self.get_session(session_id, auto_refresh=False)
        if not session:
            raise ValueError(f"Session {session_id} not found")

        session["excluded_restaurant_ids"] = []

        # 刷新 TTL
        self._refresh_session(session_id, session)

        return session

    def get_excluded_restaurants(self, session_id: str) -> List[str]:
        """
        获取排除列表

        Args:
            session_id: 会话 ID

        Returns:
            excluded_restaurant_ids
        """
        session = self.get_session(session_id, auto_refresh=False)
        if not session:
            return []

        return session.get("excluded_restaurant_ids", [])

    # ============ 位置管理 ============

    def update_location(
        self,
        session_id: str,
        lat: float,
        lng: float
    ) -> Dict:
        """
        更新用户位置

        Args:
            session_id: 会话 ID
            lat: 纬度
            lng: 经度

        Returns:
            updated_session_data
        """
        session = self.get_session(session_id, auto_refresh=False)
        if not session:
            raise ValueError(f"Session {session_id} not found")

        session["user_location"] = {"lat": lat, "lng": lng}

        # 刷新 TTL
        self._refresh_session(session_id, session)

        return session

    # ============ Session 状态检查 ============

    def session_exists(self, session_id: str) -> bool:
        """检查 session 是否存在"""
        return self.redis.get_session(session_id) is not None

    def get_session_ttl(self, session_id: str) -> int:
        """
        获取 session 剩余 TTL（秒）

        Returns:
            剩余秒数，-1 表示已过期或不存在
        """
        ttl = self.redis.client.ttl(f"session:{session_id}")
        return ttl if ttl > 0 else -1

    def delete_session(self, session_id: str):
        """删除 session"""
        self.redis.delete_session(session_id)

    # ============ 内部辅助方法 ============

    def _generate_session_id(self) -> str:
        """生成唯一的 session_id"""
        return f"sess_{uuid.uuid4().hex[:16]}"

    def _refresh_session(self, session_id: str, session_data: Dict):
        """
        刷新 session 的 TTL 和 expires_at

        Args:
            session_id: 会话 ID
            session_data: 会话数据（会被修改）
        """
        now = datetime.now()
        session_data["expires_at"] = (now + timedelta(seconds=self.ttl)).isoformat()
        self.redis.set_session(session_id, session_data, ttl=self.ttl)


# 全局单例
session_manager = SessionManager()

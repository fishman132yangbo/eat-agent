"""
测试 SessionManager - 推荐会话管理器
"""
import pytest
from unittest.mock import Mock, patch
from utils.session_manager import SessionManager
import time


@pytest.fixture
def mock_redis():
    """Mock Redis 客户端"""
    with patch('utils.session_manager.redis_client') as mock:
        # Mock get_session
        mock.get_session = Mock(return_value=None)
        # Mock set_session
        mock.set_session = Mock()
        # Mock delete_session
        mock.delete_session = Mock()
        # Mock client.ttl
        mock.client.ttl = Mock(return_value=3600)
        yield mock


@pytest.fixture
def session_manager_instance(mock_redis):
    """创建 SessionManager 实例"""
    return SessionManager()


class TestSessionCreation:
    """测试 Session 创建"""

    def test_create_session_basic(self, session_manager_instance):
        """测试创建基础 session"""
        session = session_manager_instance.create_session(
            user_id="user_123",
            conversation_id="conv_456"
        )

        assert session["user_id"] == "user_123"
        assert session["conversation_id"] == "conv_456"
        assert session["last_keyword"] is None
        assert session["excluded_restaurant_ids"] == []
        assert session["user_location"] == {}
        assert "session_id" in session
        assert session["session_id"].startswith("sess_")
        assert "created_at" in session
        assert "expires_at" in session

    def test_create_session_with_location(self, session_manager_instance):
        """测试创建带位置的 session"""
        session = session_manager_instance.create_session(
            user_id="user_123",
            conversation_id="conv_456",
            location={"lat": 39.9042, "lng": 116.4074}
        )

        assert session["user_location"] == {"lat": 39.9042, "lng": 116.4074}

    def test_get_or_create_new_session(self, session_manager_instance, mock_redis):
        """测试获取不存在的 session 时创建新的"""
        mock_redis.get_session.return_value = None

        session = session_manager_instance.get_or_create_session(
            session_id="sess_nonexistent",
            user_id="user_123",
            conversation_id="conv_456"
        )

        assert session["user_id"] == "user_123"
        assert "session_id" in session

    def test_get_or_create_existing_session(self, session_manager_instance, mock_redis):
        """测试获取已存在的 session"""
        existing_session = {
            "session_id": "sess_existing",
            "user_id": "user_123",
            "conversation_id": "conv_456",
            "last_keyword": "火锅",
            "excluded_restaurant_ids": ["rest_1"],
            "user_location": {"lat": 39.9042, "lng": 116.4074}
        }
        mock_redis.get_session.return_value = existing_session

        session = session_manager_instance.get_or_create_session(
            session_id="sess_existing",
            user_id="user_123",
            conversation_id="conv_456"
        )

        assert session["session_id"] == "sess_existing"
        assert session["last_keyword"] == "火锅"
        assert session["excluded_restaurant_ids"] == ["rest_1"]


class TestKeywordManagement:
    """测试 Keyword 管理"""

    def test_update_keyword_first_time(self, session_manager_instance, mock_redis):
        """测试首次设置 keyword"""
        session = {
            "session_id": "sess_123",
            "user_id": "user_123",
            "last_keyword": None,
            "excluded_restaurant_ids": []
        }
        mock_redis.get_session.return_value = session

        updated = session_manager_instance.update_keyword(
            session_id="sess_123",
            new_keyword="火锅"
        )

        assert updated["last_keyword"] == "火锅"
        # 首次设置不清空（因为列表本来就是空的）
        assert updated["excluded_restaurant_ids"] == []

    def test_update_keyword_same_keyword(self, session_manager_instance, mock_redis):
        """测试相同 keyword 不清空排除列表"""
        session = {
            "session_id": "sess_123",
            "user_id": "user_123",
            "last_keyword": "火锅",
            "excluded_restaurant_ids": ["rest_1", "rest_2"]
        }
        mock_redis.get_session.return_value = session

        updated = session_manager_instance.update_keyword(
            session_id="sess_123",
            new_keyword="火锅"
        )

        assert updated["last_keyword"] == "火锅"
        # 相同 keyword，保留排除列表
        assert updated["excluded_restaurant_ids"] == ["rest_1", "rest_2"]

    def test_update_keyword_changed_clears_excluded(self, session_manager_instance, mock_redis):
        """测试 keyword 变化时清空排除列表"""
        session = {
            "session_id": "sess_123",
            "user_id": "user_123",
            "last_keyword": "火锅",
            "excluded_restaurant_ids": ["rest_1", "rest_2"]
        }
        mock_redis.get_session.return_value = session

        updated = session_manager_instance.update_keyword(
            session_id="sess_123",
            new_keyword="日料",
            clear_excluded_on_change=True
        )

        assert updated["last_keyword"] == "日料"
        # keyword 变化，清空排除列表
        assert updated["excluded_restaurant_ids"] == []

    def test_update_keyword_changed_no_clear(self, session_manager_instance, mock_redis):
        """测试 keyword 变化但不清空排除列表"""
        session = {
            "session_id": "sess_123",
            "user_id": "user_123",
            "last_keyword": "火锅",
            "excluded_restaurant_ids": ["rest_1", "rest_2"]
        }
        mock_redis.get_session.return_value = session

        updated = session_manager_instance.update_keyword(
            session_id="sess_123",
            new_keyword="日料",
            clear_excluded_on_change=False
        )

        assert updated["last_keyword"] == "日料"
        # 不清空
        assert updated["excluded_restaurant_ids"] == ["rest_1", "rest_2"]


class TestExcludedRestaurants:
    """测试排除列表管理"""

    def test_add_excluded_restaurant(self, session_manager_instance, mock_redis):
        """测试添加餐厅到排除列表"""
        session = {
            "session_id": "sess_123",
            "excluded_restaurant_ids": []
        }
        mock_redis.get_session.return_value = session

        updated = session_manager_instance.add_excluded_restaurant(
            session_id="sess_123",
            restaurant_id="rest_1"
        )

        assert "rest_1" in updated["excluded_restaurant_ids"]

    def test_add_excluded_restaurant_duplicate(self, session_manager_instance, mock_redis):
        """测试添加重复餐厅（去重）"""
        session = {
            "session_id": "sess_123",
            "excluded_restaurant_ids": ["rest_1"]
        }
        mock_redis.get_session.return_value = session

        updated = session_manager_instance.add_excluded_restaurant(
            session_id="sess_123",
            restaurant_id="rest_1"
        )

        # 去重，只有一个
        assert updated["excluded_restaurant_ids"].count("rest_1") == 1

    def test_clear_excluded_restaurants(self, session_manager_instance, mock_redis):
        """测试清空排除列表"""
        session = {
            "session_id": "sess_123",
            "excluded_restaurant_ids": ["rest_1", "rest_2", "rest_3"]
        }
        mock_redis.get_session.return_value = session

        updated = session_manager_instance.clear_excluded_restaurants("sess_123")

        assert updated["excluded_restaurant_ids"] == []

    def test_get_excluded_restaurants(self, session_manager_instance, mock_redis):
        """测试获取排除列表"""
        session = {
            "session_id": "sess_123",
            "excluded_restaurant_ids": ["rest_1", "rest_2"]
        }
        mock_redis.get_session.return_value = session

        excluded = session_manager_instance.get_excluded_restaurants("sess_123")

        assert excluded == ["rest_1", "rest_2"]

    def test_get_excluded_restaurants_no_session(self, session_manager_instance, mock_redis):
        """测试获取不存在的 session 的排除列表"""
        mock_redis.get_session.return_value = None

        excluded = session_manager_instance.get_excluded_restaurants("sess_nonexistent")

        assert excluded == []


class TestLocationManagement:
    """测试位置管理"""

    def test_update_location(self, session_manager_instance, mock_redis):
        """测试更新位置"""
        session = {
            "session_id": "sess_123",
            "user_location": {}
        }
        mock_redis.get_session.return_value = session

        updated = session_manager_instance.update_location(
            session_id="sess_123",
            lat=39.9042,
            lng=116.4074
        )

        assert updated["user_location"] == {"lat": 39.9042, "lng": 116.4074}


class TestSessionStatus:
    """测试 Session 状态检查"""

    def test_session_exists(self, session_manager_instance, mock_redis):
        """测试检查 session 是否存在"""
        mock_redis.get_session.return_value = {"session_id": "sess_123"}

        exists = session_manager_instance.session_exists("sess_123")

        assert exists is True

    def test_session_not_exists(self, session_manager_instance, mock_redis):
        """测试检查不存在的 session"""
        mock_redis.get_session.return_value = None

        exists = session_manager_instance.session_exists("sess_nonexistent")

        assert exists is False

    def test_get_session_ttl(self, session_manager_instance, mock_redis):
        """测试获取 session TTL"""
        mock_redis.client.ttl.return_value = 3600

        ttl = session_manager_instance.get_session_ttl("sess_123")

        assert ttl == 3600

    def test_get_session_ttl_expired(self, session_manager_instance, mock_redis):
        """测试获取已过期 session 的 TTL"""
        mock_redis.client.ttl.return_value = -1

        ttl = session_manager_instance.get_session_ttl("sess_expired")

        assert ttl == -1

    def test_delete_session(self, session_manager_instance, mock_redis):
        """测试删除 session"""
        session_manager_instance.delete_session("sess_123")

        mock_redis.delete_session.assert_called_once_with("sess_123")


class TestTTLRefresh:
    """测试 TTL 自动刷新"""

    def test_get_session_auto_refresh(self, session_manager_instance, mock_redis):
        """测试获取 session 时自动刷新 TTL"""
        session = {
            "session_id": "sess_123",
            "user_id": "user_123",
            "expires_at": "2026-06-15T10:00:00"
        }
        mock_redis.get_session.return_value = session

        result = session_manager_instance.get_session("sess_123", auto_refresh=True)

        # 应该调用 set_session 来刷新 TTL
        assert mock_redis.set_session.called

    def test_get_session_no_refresh(self, session_manager_instance, mock_redis):
        """测试获取 session 时不刷新 TTL"""
        session = {
            "session_id": "sess_123",
            "user_id": "user_123"
        }
        mock_redis.get_session.return_value = session

        result = session_manager_instance.get_session("sess_123", auto_refresh=False)

        # 不应该调用 set_session
        assert not mock_redis.set_session.called


class TestCompleteWorkflow:
    """测试完整的推荐流程"""

    def test_complete_recommendation_workflow(self, session_manager_instance, mock_redis):
        """测试完整的推荐流程：创建 -> 推荐 -> 换一个 -> 换类型"""
        # 1. 创建 session
        mock_redis.get_session.return_value = None
        session = session_manager_instance.get_or_create_session(
            session_id=None,
            user_id="user_123",
            conversation_id="conv_456",
            location={"lat": 39.9042, "lng": 116.4074}
        )
        session_id = session["session_id"]

        # 模拟 Redis 返回这个 session
        mock_redis.get_session.return_value = session

        # 2. 首次推荐"火锅"
        session = session_manager_instance.update_keyword(session_id, "火锅")
        assert session["last_keyword"] == "火锅"
        assert session["excluded_restaurant_ids"] == []

        # 推荐了火锅 A
        session = session_manager_instance.add_excluded_restaurant(session_id, "hotpot_a")
        assert "hotpot_a" in session["excluded_restaurant_ids"]
        mock_redis.get_session.return_value = session

        # 3. 用户说"换一个"（同一类型）
        session = session_manager_instance.update_keyword(session_id, "火锅")
        assert session["last_keyword"] == "火锅"
        # 排除列表不清空
        assert "hotpot_a" in session["excluded_restaurant_ids"]

        # 推荐了火锅 B
        session = session_manager_instance.add_excluded_restaurant(session_id, "hotpot_b")
        assert "hotpot_b" in session["excluded_restaurant_ids"]
        mock_redis.get_session.return_value = session

        # 4. 用户说"推荐日料"（换类型）
        session = session_manager_instance.update_keyword(session_id, "日料")
        assert session["last_keyword"] == "日料"
        # 排除列表清空
        assert session["excluded_restaurant_ids"] == []

        # 推荐了日料 A
        session = session_manager_instance.add_excluded_restaurant(session_id, "japanese_a")
        assert "japanese_a" in session["excluded_restaurant_ids"]
        # 之前的火锅不在列表中
        assert "hotpot_a" not in session["excluded_restaurant_ids"]
        assert "hotpot_b" not in session["excluded_restaurant_ids"]

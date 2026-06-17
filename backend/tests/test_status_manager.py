"""
状态过期管理服务测试
"""

import pytest
from datetime import datetime, timedelta
from models.user import User, CurrentStatus, TastePreferences
from services.status_manager import StatusManager


@pytest.fixture
def manager():
    """创建 StatusManager 实例"""
    return StatusManager()


@pytest.fixture
def user_with_active_status():
    """创建一个有活跃状态的用户（还有5天过期）"""
    user = User(
        openid="test_user_002",
        nickname="小红",
        taste_preferences=TastePreferences(),
        current_status=CurrentStatus(
            health_goal="减肥",
            diet_restriction=["低油", "少盐"],
            expires_at=datetime.utcnow() + timedelta(days=5),
            note="夏天要瘦身"
        )
    )
    return user


@pytest.fixture
def user_with_expired_status():
    """创建一个状态已过期的用户（3天前过期）"""
    user = User(
        openid="test_user_003",
        nickname="小刚",
        taste_preferences=TastePreferences(),
        current_status=CurrentStatus(
            health_goal="增肌",
            diet_restriction=["高蛋白"],
            expires_at=datetime.utcnow() - timedelta(days=3),
            note=""
        )
    )
    return user


class TestStatusExpiry:
    """测试状态过期检查"""

    def test_check_active_status(self, manager, user_with_active_status):
        """测试检查未过期的状态"""
        expiry_info = manager.check_status_expiry(user_with_active_status)
        assert expiry_info is None

    def test_check_expired_within_7_days(self, manager, user_with_expired_status):
        """测试检查7天内过期的状态（应主动询问）"""
        expiry_info = manager.check_status_expiry(user_with_expired_status)

        assert expiry_info is not None
        assert expiry_info["expired"] is True
        assert expiry_info["action"] == "prompt"
        assert expiry_info["days_overdue"] == 3

    def test_check_expired_within_30_days(self, manager):
        """测试检查30天内过期的状态（应静默清空）"""
        user = User(
            openid="test_user_004",
            nickname="小李",
            current_status=CurrentStatus(
                health_goal="养生",
                expires_at=datetime.utcnow() - timedelta(days=15)
            )
        )

        expiry_info = manager.check_status_expiry(user)

        assert expiry_info is not None
        assert expiry_info["action"] == "silent_clear"
        assert expiry_info["days_overdue"] == 15

    def test_check_expired_over_30_days(self, manager):
        """测试检查30天后过期的状态（应完全清空）"""
        user = User(
            openid="test_user_005",
            nickname="小王",
            current_status=CurrentStatus(
                health_goal="减肥",
                expires_at=datetime.utcnow() - timedelta(days=35)
            )
        )

        expiry_info = manager.check_status_expiry(user)

        assert expiry_info is not None
        assert expiry_info["action"] == "full_clear"
        assert expiry_info["days_overdue"] == 35

    def test_check_no_status(self, manager):
        """测试检查没有设置状态的用户"""
        user = User(
            openid="test_user_006",
            nickname="小张",
            taste_preferences=TastePreferences()
        )

        expiry_info = manager.check_status_expiry(user)
        assert expiry_info is None


class TestStatusManagement:
    """测试状态管理"""

    def test_set_status(self, manager):
        """测试设置用户状态"""
        user = User(
            openid="test_user_007",
            nickname="小赵"
        )

        expires_at = manager.set_status(
            user=user,
            health_goal="减肥",
            diet_restriction=["低油", "少盐"],
            duration_days=14,
            note="坚持两周"
        )

        assert user.current_status.health_goal == "减肥"
        assert "低油" in user.current_status.diet_restriction
        assert user.current_status.note == "坚持两周"
        assert expires_at > datetime.utcnow()

        # 检查过期时间大约是14天后
        days_diff = (expires_at - datetime.utcnow()).days
        assert 13 <= days_diff <= 14

    def test_clear_status(self, manager, user_with_active_status):
        """测试清空用户状态"""
        old_status = manager.clear_status(user_with_active_status)

        assert old_status["health_goal"] == "减肥"
        assert "低油" in old_status["diet_restriction"]

        # 状态应该被清空
        assert user_with_active_status.current_status.health_goal is None
        assert len(user_with_active_status.current_status.diet_restriction) == 0

    def test_extend_status(self, manager, user_with_active_status):
        """测试延长状态有效期"""
        original_expires_at = user_with_active_status.current_status.expires_at

        new_expires_at = manager.extend_status(
            user=user_with_active_status,
            additional_days=7
        )

        # 应该延长7天
        expected_diff = (new_expires_at - original_expires_at).days
        assert expected_diff == 7

    def test_extend_status_without_expires_at(self, manager):
        """测试延长没有设置过期时间的状态"""
        user = User(
            openid="test_user_008",
            nickname="小孙",
            current_status=CurrentStatus(
                health_goal="增肌",
                expires_at=None
            )
        )

        new_expires_at = manager.extend_status(user, additional_days=14)

        assert new_expires_at is not None
        days_diff = (new_expires_at - datetime.utcnow()).days
        assert 13 <= days_diff <= 14


class TestStatusQuery:
    """测试状态查询"""

    def test_get_remaining_days(self, manager, user_with_active_status):
        """测试获取剩余天数"""
        remaining = manager.get_remaining_days(user_with_active_status)

        # 应该接近5天
        assert 4 <= remaining <= 5

    def test_get_remaining_days_expired(self, manager, user_with_expired_status):
        """测试获取已过期状态的剩余天数"""
        remaining = manager.get_remaining_days(user_with_expired_status)
        assert remaining is None

    def test_is_status_active(self, manager, user_with_active_status):
        """测试判断状态是否有效"""
        assert manager.is_status_active(user_with_active_status) is True

    def test_is_status_active_expired(self, manager, user_with_expired_status):
        """测试判断已过期状态"""
        assert manager.is_status_active(user_with_expired_status) is False

    def test_is_status_active_no_status(self, manager):
        """测试判断没有状态的用户"""
        user = User(openid="test_user_009", nickname="小周")
        assert manager.is_status_active(user) is False


class TestPromptGeneration:
    """测试提示消息生成"""

    def test_generate_prompt_message(self, manager, user_with_expired_status):
        """测试生成过期提示消息"""
        expiry_info = manager.check_status_expiry(user_with_expired_status)
        message = manager.generate_prompt_message(user_with_expired_status, expiry_info)

        assert "增肌" in message
        assert "目标" in message
        assert "天前到期" in message
        assert "已经达成目标了" in message
        assert "继续坚持" in message

    def test_generate_prompt_message_today(self, manager):
        """测试生成今天过期的提示消息"""
        user = User(
            openid="test_user_010",
            nickname="小吴",
            current_status=CurrentStatus(
                health_goal="养生",
                diet_restriction=["清淡"],
                expires_at=datetime.utcnow() - timedelta(hours=1)  # 1小时前过期
            )
        )

        expiry_info = manager.check_status_expiry(user)
        message = manager.generate_prompt_message(user, expiry_info)

        assert "今天" in message
        assert "养生" in message
        assert "清淡" in message

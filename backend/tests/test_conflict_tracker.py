"""
偏好冲突追踪服务测试
"""

import pytest
from datetime import datetime, timedelta
from models.user import User, TastePreferences, PreferenceConflict, ConflictingRequest
from services.conflict_tracker import ConflictTracker


@pytest.fixture
def tracker():
    """创建 ConflictTracker 实例"""
    return ConflictTracker()


@pytest.fixture
def user_no_spicy():
    """创建一个不吃辣的用户"""
    user = User(
        openid="test_user_001",
        nickname="小明",
        taste_preferences=TastePreferences(
            spicy_level="none",
            avoid_categories=["西餐"],
            favorite_categories=["火锅", "日料"]
        )
    )
    return user


class TestConflictDetection:
    """测试冲突检测"""

    def test_detect_spicy_conflict(self, tracker, user_no_spicy):
        """测试检测辣度冲突"""
        conflict = tracker.detect_conflict(
            user=user_no_spicy,
            field="spicy_level",
            requested_value="medium",
            context="我想吃辣的"
        )

        assert conflict is not None
        assert conflict["field"] == "spicy_level"
        assert conflict["original_value"] == "none"
        assert conflict["requested_value"] == "medium"

    def test_detect_avoid_category_conflict(self, tracker, user_no_spicy):
        """测试检测避免类型冲突"""
        conflict = tracker.detect_conflict(
            user=user_no_spicy,
            field="avoid_categories",
            requested_value="西餐",
            context="想吃西餐"
        )

        assert conflict is not None
        assert conflict["field"] == "avoid_categories"
        assert "西餐" in conflict["original_value"]

    def test_no_conflict(self, tracker, user_no_spicy):
        """测试无冲突情况"""
        conflict = tracker.detect_conflict(
            user=user_no_spicy,
            field="spicy_level",
            requested_value="none",
            context="想吃清淡的"
        )

        assert conflict is None


class TestConflictRecording:
    """测试冲突记录"""

    def test_record_first_conflict(self, tracker, user_no_spicy):
        """测试记录第一次冲突"""
        should_confirm = tracker.record_conflict(
            user=user_no_spicy,
            field="spicy_level",
            requested_value="medium",
            context="想吃川菜"
        )

        # 第一次冲突不应触发确认
        assert should_confirm is False
        assert len(user_no_spicy.preference_conflicts) == 1

        conflict = user_no_spicy.preference_conflicts[0]
        assert conflict.field == "spicy_level"
        assert conflict.conflict_count == 1

    def test_record_second_conflict_triggers_confirmation(self, tracker, user_no_spicy):
        """测试第二次冲突触发确认"""
        # 第一次冲突
        tracker.record_conflict(
            user=user_no_spicy,
            field="spicy_level",
            requested_value="medium",
            context="想吃川菜"
        )

        # 第二次冲突
        should_confirm = tracker.record_conflict(
            user=user_no_spicy,
            field="spicy_level",
            requested_value="hot",
            context="想吃火锅"
        )

        # 第二次冲突应触发确认
        assert should_confirm is True

        conflict = user_no_spicy.preference_conflicts[0]
        assert conflict.conflict_count == 2
        assert len(conflict.conflicting_requests) == 2

    def test_multiple_fields_conflicts(self, tracker, user_no_spicy):
        """测试多个字段的冲突独立追踪"""
        # 辣度冲突
        tracker.record_conflict(
            user=user_no_spicy,
            field="spicy_level",
            requested_value="medium",
            context="想吃辣的"
        )

        # 避免类型冲突
        tracker.record_conflict(
            user=user_no_spicy,
            field="avoid_categories",
            requested_value="西餐",
            context="想吃西餐"
        )

        # 应该有两个独立的冲突记录
        assert len(user_no_spicy.preference_conflicts) == 2

        fields = [c.field for c in user_no_spicy.preference_conflicts]
        assert "spicy_level" in fields
        assert "avoid_categories" in fields


class TestConflictCleaning:
    """测试冲突清理"""

    def test_clean_old_conflicts(self, tracker, user_no_spicy):
        """测试清理30天外的旧冲突"""
        # 添加一个31天前的冲突
        old_conflict = PreferenceConflict(
            field="spicy_level",
            original_value="none",
            conflicting_requests=[
                ConflictingRequest(
                    requested_value="medium",
                    timestamp=datetime.utcnow() - timedelta(days=31),
                    context="老请求"
                )
            ],
            conflict_count=1,
            last_conflict_at=datetime.utcnow() - timedelta(days=31)
        )
        user_no_spicy.preference_conflicts.append(old_conflict)

        # 添加一个新的冲突（会触发清理）
        tracker.record_conflict(
            user=user_no_spicy,
            field="avoid_categories",
            requested_value="西餐",
            context="新请求"
        )

        # 旧冲突应该被清理掉
        assert len(user_no_spicy.preference_conflicts) == 1
        assert user_no_spicy.preference_conflicts[0].field == "avoid_categories"

    def test_clear_specific_conflict(self, tracker, user_no_spicy):
        """测试清除指定字段的冲突"""
        # 记录两个字段的冲突
        tracker.record_conflict(
            user=user_no_spicy,
            field="spicy_level",
            requested_value="medium",
            context="想吃辣的"
        )
        tracker.record_conflict(
            user=user_no_spicy,
            field="avoid_categories",
            requested_value="西餐",
            context="想吃西餐"
        )

        # 清除辣度冲突
        tracker.clear_conflict(user_no_spicy, "spicy_level")

        # 只应该剩下 avoid_categories 冲突
        assert len(user_no_spicy.preference_conflicts) == 1
        assert user_no_spicy.preference_conflicts[0].field == "avoid_categories"


class TestConflictSummary:
    """测试冲突摘要"""

    def test_get_conflict_summary(self, tracker, user_no_spicy):
        """测试获取冲突摘要"""
        # 记录多次冲突
        for i in range(3):
            tracker.record_conflict(
                user=user_no_spicy,
                field="spicy_level",
                requested_value="medium",
                context=f"第{i+1}次请求"
            )

        summary = tracker.get_conflict_summary(user_no_spicy, "spicy_level")

        assert summary is not None
        assert summary["field"] == "spicy_level"
        assert summary["original_value"] == "none"
        assert summary["conflict_count"] == 3
        assert len(summary["recent_requests"]) == 3

    def test_get_nonexistent_conflict_summary(self, tracker, user_no_spicy):
        """测试获取不存在的冲突摘要"""
        summary = tracker.get_conflict_summary(user_no_spicy, "nonexistent_field")
        assert summary is None

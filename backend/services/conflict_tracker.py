"""
偏好冲突追踪服务

负责检测、记录和管理用户偏好冲突：
- 显式矛盾：立即确认
- 隐式矛盾：延迟确认（累积2次后触发）
- 30天时间窗口清理旧冲突
"""

from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
from models.user import User, PreferenceConflict, ConflictingRequest


class ConflictTracker:
    """偏好冲突追踪器"""

    # 30天时间窗口
    CONFLICT_WINDOW_DAYS = 30

    # 触发延迟确认的冲突次数阈值
    IMPLICIT_CONFLICT_THRESHOLD = 2

    def __init__(self):
        pass

    def detect_conflict(
        self,
        user: User,
        field: str,
        requested_value: Any,
        context: str = ""
    ) -> Optional[Dict[str, Any]]:
        """
        检测偏好冲突

        Args:
            user: 用户对象
            field: 冲突字段（如 "spicy_level", "avoid_categories"）
            requested_value: 用户请求的值
            context: 冲突上下文（用户的原始消息）

        Returns:
            如果检测到冲突，返回冲突信息字典；否则返回 None
        """
        # 获取用户的原始偏好值
        original_value = self._get_preference_value(user, field)

        if original_value is None:
            return None

        # 判断是否存在冲突
        has_conflict = self._is_conflicting(field, original_value, requested_value)

        if not has_conflict:
            return None

        # 返回冲突信息
        return {
            "field": field,
            "original_value": original_value,
            "requested_value": requested_value,
            "context": context
        }

    def record_conflict(
        self,
        user: User,
        field: str,
        requested_value: Any,
        context: str = ""
    ) -> bool:
        """
        记录冲突到 preference_conflicts

        Args:
            user: 用户对象
            field: 冲突字段
            requested_value: 请求的值
            context: 上下文

        Returns:
            是否触发确认（True = 需要立即确认用户）
        """
        # 清理30天外的旧冲突
        self._clean_old_conflicts(user)

        # 查找现有的冲突记录
        conflict_record = self._find_conflict_record(user, field)

        now = datetime.utcnow()
        conflicting_request = ConflictingRequest(
            requested_value=str(requested_value),
            timestamp=now,
            context=context
        )

        if conflict_record:
            # 更新现有记录
            conflict_record.conflicting_requests.append(conflicting_request)
            conflict_record.conflict_count += 1
            conflict_record.last_conflict_at = now
        else:
            # 创建新记录
            original_value = self._get_preference_value(user, field)
            new_conflict = PreferenceConflict(
                field=field,
                original_value=str(original_value),
                conflicting_requests=[conflicting_request],
                conflict_count=1,
                last_conflict_at=now
            )
            user.preference_conflicts.append(new_conflict)
            conflict_record = new_conflict

        # 判断是否触发确认（达到阈值）
        return conflict_record.conflict_count >= self.IMPLICIT_CONFLICT_THRESHOLD

    def clear_conflict(self, user: User, field: str):
        """
        清除指定字段的冲突记录

        Args:
            user: 用户对象
            field: 冲突字段
        """
        user.preference_conflicts = [
            c for c in user.preference_conflicts if c.field != field
        ]

    def get_conflict_summary(self, user: User, field: str) -> Optional[Dict[str, Any]]:
        """
        获取冲突摘要（用于生成确认对话）

        Args:
            user: 用户对象
            field: 冲突字段

        Returns:
            冲突摘要字典，包含原始值、冲突次数、最近请求等
        """
        conflict_record = self._find_conflict_record(user, field)

        if not conflict_record:
            return None

        # 获取最近的请求
        recent_requests = sorted(
            conflict_record.conflicting_requests,
            key=lambda x: x.timestamp,
            reverse=True
        )[:3]  # 最近3次

        return {
            "field": field,
            "original_value": conflict_record.original_value,
            "conflict_count": conflict_record.conflict_count,
            "last_conflict_at": conflict_record.last_conflict_at,
            "recent_requests": [
                {
                    "requested_value": req.requested_value,
                    "context": req.context,
                    "timestamp": req.timestamp
                }
                for req in recent_requests
            ]
        }

    def _get_preference_value(self, user: User, field: str) -> Any:
        """
        获取用户偏好字段的值

        Args:
            user: 用户对象
            field: 字段名

        Returns:
            字段值，如果字段不存在返回 None
        """
        if field in ["spicy_level", "favorite_categories", "avoid_categories",
                     "price_range", "distance_tolerance"]:
            return getattr(user.taste_preferences, field, None)

        return None

    def _is_conflicting(self, field: str, original_value: Any, requested_value: Any) -> bool:
        """
        判断是否存在冲突

        Args:
            field: 字段名
            original_value: 原始值
            requested_value: 请求的值

        Returns:
            True 表示存在冲突
        """
        if field == "spicy_level":
            # 辣度冲突：如果用户设置为 "none"，但请求辣的
            if original_value == "none" and requested_value in ["mild", "medium", "hot", "extra_hot"]:
                return True

        elif field == "avoid_categories":
            # 避免的类型冲突：用户请求的类型在避免列表中
            if requested_value in original_value:
                return True

        elif field == "favorite_categories":
            # 喜欢的类型冲突（较少见，但可能发生）
            # 例如：用户原本喜欢火锅，但明确说"不想吃火锅"
            pass

        return False

    def _find_conflict_record(self, user: User, field: str) -> Optional[PreferenceConflict]:
        """
        查找现有的冲突记录

        Args:
            user: 用户对象
            field: 字段名

        Returns:
            冲突记录对象，如果不存在返回 None
        """
        for conflict in user.preference_conflicts:
            if conflict.field == field:
                return conflict
        return None

    def _clean_old_conflicts(self, user: User):
        """
        清理30天外的旧冲突记录

        Args:
            user: 用户对象
        """
        cutoff_date = datetime.utcnow() - timedelta(days=self.CONFLICT_WINDOW_DAYS)

        # 过滤掉超过30天的冲突
        user.preference_conflicts = [
            conflict for conflict in user.preference_conflicts
            if conflict.last_conflict_at and conflict.last_conflict_at > cutoff_date
        ]

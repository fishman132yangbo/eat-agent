"""
偏好冲突处理服务
根据 PRD v2.0 第七.3节实现
"""
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from models.user import User, PreferenceConflict, ConflictingRequest
from models.conversation import IntentAnalysis, ConflictDetection, ActionButton


class ConflictHandler:
    """处理用户偏好冲突"""

    # 隐式冲突触发阈值（需要2次冲突）
    IMPLICIT_CONFLICT_THRESHOLD = 2
    # 隐式冲突时间窗口（30天）
    IMPLICIT_CONFLICT_WINDOW_DAYS = 30

    def __init__(self):
        pass

    def check_conflict(
        self,
        user: User,
        intent_analysis: IntentAnalysis
    ) -> Optional[Dict[str, Any]]:
        """
        检查是否存在偏好冲突

        Args:
            user: 用户对象
            intent_analysis: LLM 意图分析结果

        Returns:
            如果有冲突需要处理，返回冲突信息字典，否则返回 None
        """
        conflict = intent_analysis.conflict_detected

        if not conflict.has_conflict:
            return None

        # 显式冲突：立即确认
        if conflict.conflict_type == "explicit":
            return self._handle_explicit_conflict(user, conflict)

        # 隐式冲突：延迟确认（需要累积到2次）
        elif conflict.conflict_type == "implicit":
            return self._handle_implicit_conflict(user, conflict)

        return None

    def _handle_explicit_conflict(
        self,
        user: User,
        conflict: ConflictDetection
    ) -> Dict[str, Any]:
        """
        处理显式冲突（立即确认）

        示例：
        用户偏好：不吃辣
        用户说："想吃麻婆豆腐"（必然辣的菜品）
        """
        field = conflict.conflicting_field
        original_value = conflict.original_value
        requested_value = conflict.requested_value

        # 构造确认消息
        message = f"你之前说{self._format_preference(field, original_value)}的呀，是改变想法了吗？"

        # 提供三个选项
        actions = [
            ActionButton(
                label=f"是的，我现在{self._format_preference(field, requested_value)}了",
                action="update_preference_permanent",
                value=requested_value
            ),
            ActionButton(
                label="只是今天想吃",
                action="fulfill_once",
                value=requested_value
            ),
            ActionButton(
                label=f"我还是{self._format_preference(field, original_value)}",
                action="keep_preference",
                value=original_value
            )
        ]

        return {
            "type": "clarification",
            "message": message,
            "actions": actions,
            "conflict_info": {
                "conflict_type": "explicit",
                "field": field,
                "original_value": original_value,
                "requested_value": requested_value
            }
        }

    def _handle_implicit_conflict(
        self,
        user: User,
        conflict: ConflictDetection
    ) -> Optional[Dict[str, Any]]:
        """
        处理隐式冲突（延迟确认）

        示例：
        用户偏好：不吃辣
        第1次："想吃川菜" → 记录冲突，推荐不辣的川菜
        第2次："想吃火锅" → 触发确认对话
        """
        field = conflict.conflicting_field
        original_value = conflict.original_value
        requested_value = conflict.requested_value

        # 查找或创建冲突记录
        existing_conflict = self._find_conflict_record(user, field)

        if existing_conflict:
            # 检查时间窗口（30天内）
            if existing_conflict.last_conflict_at:
                days_since_last = (datetime.utcnow() - existing_conflict.last_conflict_at).days
                if days_since_last > self.IMPLICIT_CONFLICT_WINDOW_DAYS:
                    # 超过30天，重置计数
                    existing_conflict.conflict_count = 1
                    existing_conflict.conflicting_requests = [
                        ConflictingRequest(
                            requested_value=requested_value,
                            timestamp=datetime.utcnow(),
                            context=""
                        )
                    ]
                    existing_conflict.last_conflict_at = datetime.utcnow()
                    return None  # 第1次，不触发确认
                else:
                    # 30天内，累加计数
                    existing_conflict.conflict_count += 1
                    existing_conflict.conflicting_requests.append(
                        ConflictingRequest(
                            requested_value=requested_value,
                            timestamp=datetime.utcnow(),
                            context=""
                        )
                    )
                    existing_conflict.last_conflict_at = datetime.utcnow()
            else:
                # 首次冲突
                existing_conflict.conflict_count = 1
                existing_conflict.last_conflict_at = datetime.utcnow()
                existing_conflict.conflicting_requests = [
                    ConflictingRequest(
                        requested_value=requested_value,
                        timestamp=datetime.utcnow(),
                        context=""
                    )
                ]
                return None
        else:
            # 创建新的冲突记录
            new_conflict = PreferenceConflict(
                field=field,
                original_value=original_value,
                conflicting_requests=[
                    ConflictingRequest(
                        requested_value=requested_value,
                        timestamp=datetime.utcnow(),
                        context=""
                    )
                ],
                conflict_count=1,
                last_conflict_at=datetime.utcnow()
            )
            user.preference_conflicts.append(new_conflict)
            return None  # 第1次，不触发确认

        # 检查是否达到阈值
        if existing_conflict.conflict_count >= self.IMPLICIT_CONFLICT_THRESHOLD:
            # 触发确认对话
            message = (
                f"我发现你最近常提{self._format_category(requested_value)}餐厅，"
                f"但你之前说过{self._format_preference(field, original_value)} 🤔\n"
                f"是改变想法了吗？"
            )

            actions = [
                ActionButton(
                    label=f"是的，我现在{self._format_preference(field, requested_value)}了",
                    action="update_preference_permanent",
                    value=requested_value
                ),
                ActionButton(
                    label=f"我还是{self._format_preference(field, original_value)}",
                    action="keep_preference",
                    value=original_value
                )
            ]

            # 重置冲突计数（避免重复触发）
            existing_conflict.conflict_count = 0

            return {
                "type": "clarification",
                "message": message,
                "actions": actions,
                "conflict_info": {
                    "conflict_type": "implicit",
                    "field": field,
                    "original_value": original_value,
                    "requested_value": requested_value
                }
            }

        return None  # 未达到阈值，继续累积

    def _find_conflict_record(
        self,
        user: User,
        field: str
    ) -> Optional[PreferenceConflict]:
        """查找用户的冲突记录"""
        for conflict in user.preference_conflicts:
            if conflict.field == field:
                return conflict
        return None

    def _format_preference(self, field: str, value: str) -> str:
        """格式化偏好描述"""
        if field == "spicy_level":
            spicy_map = {
                "none": "不吃辣",
                "mild": "微辣",
                "medium": "中辣",
                "hot": "特辣",
                "extra_hot": "超辣"
            }
            return spicy_map.get(value, value)
        elif field == "avoid_categories":
            return f"不吃{value}"
        elif field == "favorite_categories":
            return f"喜欢吃{value}"
        else:
            return value

    def _format_category(self, category: str) -> str:
        """格式化品类描述"""
        # 如果是辣度相关的品类，给出友好描述
        spicy_categories = ["川菜", "火锅", "湘菜", "麻辣烫"]
        if category in spicy_categories:
            return "辣的"
        return category

    def handle_conflict_response(
        self,
        user: User,
        action: str,
        field: str,
        value: str
    ) -> Dict[str, Any]:
        """
        处理用户的冲突响应选择

        Args:
            user: 用户对象
            action: 用户选择的动作 (update_preference_permanent, fulfill_once, keep_preference)
            field: 冲突字段
            value: 值

        Returns:
            处理结果
        """
        if action == "update_preference_permanent":
            # 永久更新偏好
            self._update_user_preference(user, field, value)

            # 清除该字段的冲突记录
            user.preference_conflicts = [
                c for c in user.preference_conflicts if c.field != field
            ]

            return {
                "updated": True,
                "message": f"好的，已更新你的偏好为{self._format_preference(field, value)} 👌"
            }

        elif action == "fulfill_once":
            # 临时满足，不更新偏好
            return {
                "updated": False,
                "message": "好的，这次就按你说的推荐！😊"
            }

        elif action == "keep_preference":
            # 保持原偏好
            return {
                "updated": False,
                "message": "收到！继续按你的偏好推荐 👌"
            }

        else:
            return {
                "updated": False,
                "message": "好的"
            }

    def _update_user_preference(self, user: User, field: str, value: str):
        """更新用户偏好"""
        if field == "spicy_level":
            user.taste_preferences.spicy_level = value
        elif field == "avoid_categories":
            # 从避免列表中移除
            if value in user.taste_preferences.avoid_categories:
                user.taste_preferences.avoid_categories.remove(value)
        elif field == "favorite_categories":
            # 添加到喜欢列表
            if value not in user.taste_preferences.favorite_categories:
                user.taste_preferences.favorite_categories.append(value)


# 全局实例
conflict_handler = ConflictHandler()

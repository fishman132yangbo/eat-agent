"""
状态过期管理服务

负责检查和处理用户的临时状态过期：
- 7天内过期：主动询问用户是否继续
- 30天内过期：静默清空但保留历史记录
- 30天后：完全清空
"""

from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from models.user import User, CurrentStatus


class StatusManager:
    """状态过期管理器"""

    # 时间窗口定义
    PROMPT_WINDOW_DAYS = 7    # 7天内主动询问
    SILENT_CLEAR_DAYS = 30    # 30天内静默清空
    FULL_CLEAR_DAYS = 30      # 30天后完全清空

    def __init__(self):
        pass

    def check_status_expiry(self, user: User) -> Optional[Dict[str, Any]]:
        """
        检查用户状态是否过期

        Args:
            user: 用户对象

        Returns:
            如果状态过期，返回过期信息字典；否则返回 None
            {
                "expired": True/False,
                "days_overdue": 过期天数,
                "action": "prompt" | "silent_clear" | "full_clear",
                "status_info": {
                    "health_goal": "...",
                    "diet_restriction": [...],
                    "expires_at": "..."
                }
            }
        """
        # 如果没有设置状态或没有过期时间，返回 None
        if not user.current_status or not user.current_status.expires_at:
            return None

        now = datetime.utcnow()
        expires_at = user.current_status.expires_at

        # 如果还没过期，返回 None
        if now < expires_at:
            return None

        # 计算过期天数
        days_overdue = (now - expires_at).days

        # 确定处理动作
        if days_overdue <= self.PROMPT_WINDOW_DAYS:
            action = "prompt"
        elif days_overdue <= self.SILENT_CLEAR_DAYS:
            action = "silent_clear"
        else:
            action = "full_clear"

        return {
            "expired": True,
            "days_overdue": days_overdue,
            "action": action,
            "status_info": {
                "health_goal": user.current_status.health_goal,
                "diet_restriction": user.current_status.diet_restriction,
                "expires_at": expires_at.isoformat(),
                "note": user.current_status.note
            }
        }

    def clear_status(self, user: User, save_to_history: bool = False) -> Dict[str, Any]:
        """
        清空用户的当前状态

        Args:
            user: 用户对象
            save_to_history: 是否保存到历史记录（暂未实现）

        Returns:
            清空前的状态信息
        """
        # 保存旧状态信息
        old_status = {
            "health_goal": user.current_status.health_goal,
            "diet_restriction": user.current_status.diet_restriction.copy(),
            "expires_at": user.current_status.expires_at,
            "note": user.current_status.note
        }

        # 清空状态
        user.current_status = CurrentStatus()

        # TODO: 如果需要保存到历史记录，这里可以添加逻辑
        # 例如：保存到 MongoDB 的 status_history 集合

        return old_status

    def extend_status(
        self,
        user: User,
        additional_days: int
    ) -> datetime:
        """
        延长用户状态的有效期

        Args:
            user: 用户对象
            additional_days: 延长的天数

        Returns:
            新的过期时间
        """
        if not user.current_status.expires_at:
            # 如果没有设置过期时间，从现在开始计算
            new_expires_at = datetime.utcnow() + timedelta(days=additional_days)
        else:
            # 从当前过期时间延长
            new_expires_at = user.current_status.expires_at + timedelta(days=additional_days)

        user.current_status.expires_at = new_expires_at
        return new_expires_at

    def set_status(
        self,
        user: User,
        health_goal: Optional[str] = None,
        diet_restriction: Optional[list] = None,
        duration_days: int = 7,
        note: str = ""
    ) -> datetime:
        """
        设置用户的临时状态

        Args:
            user: 用户对象
            health_goal: 健康目标（减肥/增肌/养生）
            diet_restriction: 饮食限制列表
            duration_days: 持续天数
            note: 备注

        Returns:
            过期时间
        """
        expires_at = datetime.utcnow() + timedelta(days=duration_days)

        user.current_status.health_goal = health_goal
        user.current_status.diet_restriction = diet_restriction or []
        user.current_status.expires_at = expires_at
        user.current_status.note = note

        return expires_at

    def get_remaining_days(self, user: User) -> Optional[int]:
        """
        获取状态剩余天数

        Args:
            user: 用户对象

        Returns:
            剩余天数，如果状态不存在或已过期返回 None
        """
        if not user.current_status or not user.current_status.expires_at:
            return None

        now = datetime.utcnow()
        expires_at = user.current_status.expires_at

        if now >= expires_at:
            return None

        remaining = (expires_at - now).days
        return max(0, remaining)  # 确保不返回负数

    def is_status_active(self, user: User) -> bool:
        """
        判断用户状态是否有效

        Args:
            user: 用户对象

        Returns:
            True 表示状态有效且未过期
        """
        if not user.current_status or not user.current_status.health_goal:
            return False

        if not user.current_status.expires_at:
            return False

        now = datetime.utcnow()
        return now < user.current_status.expires_at

    def generate_prompt_message(self, user: User, expiry_info: Dict[str, Any]) -> str:
        """
        生成过期提示消息（用于 LLM）

        Args:
            user: 用户对象
            expiry_info: 过期信息（来自 check_status_expiry）

        Returns:
            提示消息文本
        """
        status_info = expiry_info["status_info"]
        health_goal = status_info.get("health_goal", "")
        days_overdue = expiry_info["days_overdue"]

        if days_overdue == 0:
            time_desc = "今天"
        elif days_overdue == 1:
            time_desc = "昨天"
        else:
            time_desc = f"{days_overdue}天前"

        message = f"你设置的{health_goal}目标在{time_desc}到期了"

        # 添加饮食限制信息
        diet_restriction = status_info.get("diet_restriction", [])
        if diet_restriction:
            restrictions = "、".join(diet_restriction)
            message += f"（{restrictions}）"

        message += "，这段时间坚持得怎么样？\n\n"
        message += "💪 [已经达成目标了]\n"
        message += f"🔄 [继续坚持{health_goal}]\n"
        message += "😋 [不坚持了，随便吃]"

        return message

"""
健康过滤模块
根据用户的健康目标（减肥/增肌/养生）对餐厅进行过滤和评分
"""

from typing import List, Dict, Optional


class HealthFilter:
    """
    健康过滤器

    根据 PRD v2.0 第 3.4 节的健康过滤规则：
    - 减肥：优先沙拉、轻食、日料、蒸菜；避免火锅、烧烤、油炸
    - 增肌：优先牛排、鸡胸肉、高蛋白；避免高糖、高油
    - 养生：优先清淡、有机、少油盐；避免重油重盐
    """

    # 健康评分规则：品类 -> 健康目标 -> 评分（-1~1）
    HEALTH_SCORES = {
        "减肥": {
            # 优先推荐（正分）
            "沙拉": 1.0,
            "轻食": 1.0,
            "日料": 0.8,
            "日本料理": 0.8,
            "寿司": 0.8,
            "刺身": 0.8,
            "蒸菜": 0.9,
            "清汤火锅": 0.7,
            "椰子鸡": 0.7,
            "潮汕牛肉火锅": 0.6,
            "蔬菜": 0.9,
            "水果": 0.9,

            # 避免推荐（负分）
            "火锅": -0.6,
            "烧烤": -0.8,
            "油炸": -1.0,
            "炸鸡": -1.0,
            "汉堡": -0.9,
            "快餐": -0.7,
            "烤肉": -0.8,
            "麻辣烫": -0.5,
            "串串": -0.6,
            "川菜": -0.4,
            "湘菜": -0.4,
            "东北菜": -0.5,
        },
        "增肌": {
            # 优先推荐（正分）
            "牛排": 1.0,
            "西餐": 0.7,
            "烤肉": 0.8,
            "日料": 0.7,
            "鸡胸肉": 1.0,
            "健身餐": 1.0,
            "轻食": 0.8,
            "海鲜": 0.8,
            "火锅": 0.5,  # 可以选择高蛋白食材

            # 避免推荐（负分）
            "甜品": -0.9,
            "奶茶": -0.8,
            "蛋糕": -0.9,
            "面包": -0.6,
            "快餐": -0.7,
            "油炸": -0.8,
        },
        "养生": {
            # 优先推荐（正分）
            "清淡": 1.0,
            "蒸菜": 1.0,
            "粥": 0.9,
            "素食": 0.9,
            "日料": 0.8,
            "椰子鸡": 0.8,
            "药膳": 1.0,
            "养生汤": 1.0,
            "有机": 0.9,

            # 避免推荐（负分）
            "烧烤": -0.9,
            "火锅": -0.6,
            "麻辣烫": -0.8,
            "川菜": -0.7,
            "湘菜": -0.7,
            "油炸": -1.0,
            "快餐": -0.8,
            "重庆小面": -0.6,
        }
    }

    @staticmethod
    def calculate_health_score(
        restaurant: Dict,
        health_goal: Optional[str]
    ) -> float:
        """
        计算餐厅的健康评分

        Args:
            restaurant: 餐厅信息（包含 type/category）
            health_goal: 健康目标（减肥/增肌/养生）

        Returns:
            健康评分：-1.0 ~ 1.0
            - 正分：符合健康目标，应该优先推荐
            - 负分：不符合健康目标，应该降低优先级
            - 0：中性，不影响推荐
        """
        if not health_goal or health_goal not in HealthFilter.HEALTH_SCORES:
            return 0.0

        # 获取餐厅品类
        category = restaurant.get("type") or restaurant.get("category") or ""

        # 查找匹配的健康评分
        goal_scores = HealthFilter.HEALTH_SCORES[health_goal]

        # 精确匹配
        if category in goal_scores:
            return goal_scores[category]

        # 模糊匹配（餐厅名称或品类包含关键词）
        restaurant_name = restaurant.get("name", "").lower()
        category_lower = category.lower()

        for keyword, score in goal_scores.items():
            if keyword in category or keyword.lower() in category_lower:
                return score
            if keyword in restaurant_name or keyword.lower() in restaurant_name:
                return score * 0.8  # 名称匹配权重稍低

        return 0.0

    @staticmethod
    def filter_by_health_goal(
        restaurants: List[Dict],
        health_goal: Optional[str],
        threshold: float = -0.5
    ) -> List[Dict]:
        """
        根据健康目标过滤餐厅（软约束）

        Args:
            restaurants: 餐厅列表
            health_goal: 健康目标
            threshold: 过滤阈值（低于此分数的餐厅会被过滤掉）

        Returns:
            过滤后的餐厅列表
        """
        if not health_goal:
            return restaurants

        filtered = []
        for restaurant in restaurants:
            score = HealthFilter.calculate_health_score(restaurant, health_goal)
            # 只过滤掉明显不符合健康目标的餐厅（评分过低）
            if score >= threshold:
                restaurant["_health_score"] = score
                filtered.append(restaurant)

        return filtered

    @staticmethod
    def get_health_tips(health_goal: Optional[str]) -> str:
        """
        获取健康目标的提示语

        Args:
            health_goal: 健康目标

        Returns:
            提示语
        """
        tips = {
            "减肥": "正在为你优先推荐低油低卡的餐厅 💪",
            "增肌": "正在为你优先推荐高蛋白的餐厅 💪",
            "养生": "正在为你优先推荐清淡养生的餐厅 🍵"
        }
        return tips.get(health_goal, "")


health_filter = HealthFilter()

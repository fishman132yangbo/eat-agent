"""
个性化推荐引擎
实现三级优先级排序、健康过滤、LLM 推荐理由生成
根据 PRD v2.0 第 3.4 节实现
"""

import random
from typing import List, Dict, Optional
from models.user import User
from services.health_filter import health_filter
from services.llm import llm_service
from math import radians, cos, sin, asin, sqrt


class RecommenderService:
    """
    个性化推荐引擎

    推荐流程：
    1. 用户输入 + 定位
    2. LLM 意图解析
    3. POI 搜索（高德地图 API）
    4. 多层过滤
       - 硬约束：avoid_categories（最高优先级）
       - 软约束：health_goal
       - 加分项：favorite_categories
    5. 智能排序
       score = 0.5 * rating + 0.3 * popularity + 0.2 * distance_score + random_factor
    6. LLM 生成推荐理由
    """

    @staticmethod
    def recommend_personalized(
        restaurants: List[Dict],
        user: User,
        user_lat: float,
        user_lng: float,
        exclude_ids: Optional[List[str]] = None
    ) -> List[Dict]:
        """
        个性化推荐（完整版）

        Args:
            restaurants: 原始餐厅列表
            user: 用户对象
            user_lat: 用户纬度
            user_lng: 用户经度
            exclude_ids: 排除的餐厅 ID 列表

        Returns:
            排序后的餐厅列表（带推荐理由）
        """
        exclude_ids = exclude_ids or []

        # ===== 优先级 1：硬约束（avoid_categories）=====
        filtered = RecommenderService._apply_hard_constraints(
            restaurants,
            user.taste_preferences.avoid_categories,
            exclude_ids
        )

        if not filtered:
            return []

        # ===== 优先级 2：软约束（health_goal）=====
        filtered = RecommenderService._apply_soft_constraints(
            filtered,
            user.current_status.health_goal
        )

        if not filtered:
            return []

        # ===== 优先级 3：加分项（favorite_categories）=====
        # 计算每个餐厅的综合评分
        for restaurant in filtered:
            score = RecommenderService._calculate_comprehensive_score(
                restaurant,
                user,
                user_lat,
                user_lng
            )
            restaurant["_final_score"] = score

        # 按综合评分排序
        sorted_restaurants = sorted(
            filtered,
            key=lambda x: x["_final_score"],
            reverse=True
        )

        # ===== 生成推荐理由（LLM）=====
        for restaurant in sorted_restaurants[:5]:  # 只为前5个生成理由
            restaurant["reason"] = RecommenderService._generate_reason(
                restaurant,
                user
            )

        return sorted_restaurants

    @staticmethod
    def _apply_hard_constraints(
        restaurants: List[Dict],
        avoid_categories: List[str],
        exclude_ids: List[str]
    ) -> List[Dict]:
        """
        应用硬约束（优先级 1）

        硬约束规则：
        - 用户明确说不吃的，绝不推荐
        - 已经推荐过的餐厅（exclude_ids）也要排除
        """
        filtered = []

        for restaurant in restaurants:
            # 排除已推荐的餐厅
            if restaurant["id"] in exclude_ids:
                continue

            # 排除用户不喜欢的品类
            category = restaurant.get("type") or restaurant.get("category") or ""
            if any(avoid_cat in category for avoid_cat in avoid_categories):
                continue

            # 排除评分过低的餐厅（基础质量保证）
            if restaurant.get("rating", 4.0) < 3.5:
                continue

            filtered.append(restaurant)

        return filtered

    @staticmethod
    def _apply_soft_constraints(
        restaurants: List[Dict],
        health_goal: Optional[str]
    ) -> List[Dict]:
        """
        应用软约束（优先级 2）

        软约束规则：
        - 在允许的品类中，优先推荐健康的
        - 不会完全过滤掉不健康的餐厅，只是降低优先级
        """
        # 计算健康评分
        for restaurant in restaurants:
            health_score = health_filter.calculate_health_score(
                restaurant,
                health_goal
            )
            restaurant["_health_score"] = health_score

        # 过滤掉明显不符合健康目标的餐厅（评分 < -0.5）
        if health_goal:
            filtered = [r for r in restaurants if r["_health_score"] >= -0.5]
            return filtered if filtered else restaurants  # 如果过滤后没有餐厅，返回原列表

        return restaurants

    @staticmethod
    def _calculate_comprehensive_score(
        restaurant: Dict,
        user: User,
        user_lat: float,
        user_lng: float
    ) -> float:
        """
        计算综合评分（优先级 3）

        评分公式：
        score = 0.5 * rating_score
              + 0.3 * popularity_score
              + 0.2 * distance_score
              + favorite_bonus
              + health_bonus
              + random_factor

        优先级 3（加分项）：
        - 在满足上述条件下，优先推荐 favorite_categories
        """
        # 1. 评分归一化（0-5 -> 0-1）
        rating = restaurant.get("rating", 4.0)
        rating_score = rating / 5.0

        # 2. 距离归一化（距离越近分数越高，最远5km）
        distance_meters = RecommenderService._calculate_distance(
            user_lat, user_lng,
            restaurant["location"]["lat"],
            restaurant["location"]["lng"]
        )
        distance_score = max(0, 1 - (distance_meters / 5000))

        # 3. 人气度（暂时使用固定值，后续可根据评论数等计算）
        popularity_score = 0.7

        # 4. 喜欢的品类加分（优先级 3）
        favorite_bonus = 0.0
        category = restaurant.get("type") or restaurant.get("category") or ""
        for fav_cat in user.taste_preferences.favorite_categories:
            if fav_cat in category:
                favorite_bonus = 0.15  # 喜欢的品类加 15%
                break

        # 5. 健康评分加成（软约束）
        health_bonus = restaurant.get("_health_score", 0.0) * 0.1

        # 6. 随机因子（增加多样性）
        random_factor = random.uniform(0, 0.1)

        # 综合评分
        score = (
            rating_score * 0.5 +
            popularity_score * 0.3 +
            distance_score * 0.2 +
            favorite_bonus +
            health_bonus +
            random_factor
        )

        return score

    @staticmethod
    def _calculate_distance(
        lat1: float,
        lng1: float,
        lat2: float,
        lng2: float
    ) -> float:
        """
        计算两点间距离（米）- 哈弗辛公式
        """
        # 转换为弧度
        lat1, lng1, lat2, lng2 = map(radians, [lat1, lng1, lat2, lng2])

        # 哈弗辛公式
        dlng = lng2 - lng1
        dlat = lat2 - lat1
        a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlng/2)**2
        c = 2 * asin(sqrt(a))
        r = 6371000  # 地球平均半径（米）

        return c * r

    @staticmethod
    def _generate_reason(
        restaurant: Dict,
        user: User
    ) -> str:
        """
        生成推荐理由（LLM）

        根据 PRD v2.0 第 5.2 节实现：
        - 50-100字
        - 说明为什么推荐（距离、评分、口味、健康等）
        - 结合用户当前状态
        - 口语化、真诚，像朋友推荐
        - 带 emoji
        """
        # 构造用户画像
        user_profile = {
            "current_status": {
                "health_goal": user.current_status.health_goal
            },
            "taste_preferences": {
                "favorite_categories": user.taste_preferences.favorite_categories
            }
        }

        # 调用 LLM 生成推荐理由
        reason = llm_service.generate_reason(
            restaurant_name=restaurant["name"],
            rating=restaurant.get("rating", 4.0),
            distance=restaurant.get("distance", "未知"),
            user_profile=user_profile
        )

        return reason


recommender_service = RecommenderService()

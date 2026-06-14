import random
from typing import List


class RankingService:
    @staticmethod
    def calculate_score(restaurant: dict, user_lat: float, user_lng: float) -> float:
        """
        计算餐厅评分
        score = rating*0.5 + popularity*0.3 + (1/distance)*0.2 + random
        """
        rating = restaurant.get("rating", 4.0)

        # 计算距离（米）
        distance = RankingService._calculate_distance_meters(
            user_lat, user_lng,
            restaurant["location"]["lat"],
            restaurant["location"]["lng"]
        )

        # 归一化评分 (0-5 -> 0-1)
        rating_normalized = rating / 5.0

        # 归一化距离 (距离越近分数越高，最远5km)
        distance_normalized = max(0, 1 - (distance / 5000))

        # 人气度（暂时使用固定值，可以后续根据评论数等计算）
        popularity_normalized = 0.7

        # 随机因子 (0-0.1)
        random_factor = random.uniform(0, 0.1)

        score = (
            rating_normalized * 0.5 +
            popularity_normalized * 0.3 +
            distance_normalized * 0.2 +
            random_factor
        )

        return score

    @staticmethod
    def _calculate_distance_meters(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
        """计算两点间距离（米）- 简化的哈弗辛公式"""
        from math import radians, cos, sin, asin, sqrt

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
    def rank_restaurants(restaurants: List[dict], user_lat: float, user_lng: float, exclude_ids: List[str] = None) -> List[dict]:
        """
        对餐厅列表进行排序
        """
        exclude_ids = exclude_ids or []

        # 过滤掉已排除的餐厅
        filtered = [r for r in restaurants if r["id"] not in exclude_ids]

        # 过滤评分过低的餐厅
        filtered = [r for r in filtered if r.get("rating", 4.0) >= 3.5]

        if not filtered:
            return []

        # 计算每个餐厅的分数
        for restaurant in filtered:
            restaurant["_score"] = RankingService.calculate_score(restaurant, user_lat, user_lng)

        # 按分数排序
        sorted_restaurants = sorted(filtered, key=lambda x: x["_score"], reverse=True)

        return sorted_restaurants


ranking_service = RankingService()

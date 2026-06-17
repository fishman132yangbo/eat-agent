"""
测试推荐 API - 排除列表与 Session 管理
"""
import pytest
from fastapi.testclient import TestClient
from unittest.mock import Mock, patch, AsyncMock
from main import app

client = TestClient(app)


@pytest.fixture
def mock_map_service():
    """Mock 高德地图服务"""
    with patch('api.recommend.map_service') as mock:
        # Mock search_nearby_restaurants
        mock.search_nearby_restaurants = AsyncMock(return_value=[
            {
                "id": "rest_1",
                "name": "火锅A",
                "rating": 4.5,
                "distance": "500m",
                "address": "地址A",
                "location": {"lat": 39.9042, "lng": 116.4074}
            },
            {
                "id": "rest_2",
                "name": "火锅B",
                "rating": 4.3,
                "distance": "800m",
                "address": "地址B",
                "location": {"lat": 39.9042, "lng": 116.4074}
            },
            {
                "id": "rest_3",
                "name": "火锅C",
                "rating": 4.0,
                "distance": "1200m",
                "address": "地址C",
                "location": {"lat": 39.9042, "lng": 116.4074}
            }
        ])
        # Mock get_navigation_url
        mock.get_navigation_url = Mock(return_value="https://map.example.com")
        yield mock


@pytest.fixture
def mock_llm_service():
    """Mock LLM 服务"""
    with patch('api.recommend.llm_service') as mock:
        mock.generate_reason = Mock(return_value="这家火锅很不错！")
        yield mock


@pytest.fixture
def mock_ranking_service():
    """Mock 排序服务"""
    with patch('api.recommend.ranking_service') as mock:
        def rank_restaurants(restaurants, lat, lng, excluded_ids):
            # 简单过滤排除的餐厅，按评分排序
            filtered = [r for r in restaurants if r["id"] not in excluded_ids]
            return sorted(filtered, key=lambda x: x["rating"], reverse=True)

        mock.rank_restaurants = Mock(side_effect=rank_restaurants)
        yield mock


@pytest.fixture
def mock_session_manager():
    """Mock SessionManager"""
    with patch('api.recommend.session_manager') as mock:
        yield mock


class TestRecommendationFlow:
    """测试推荐流程"""

    def test_first_recommendation(
        self,
        mock_map_service,
        mock_llm_service,
        mock_ranking_service,
        mock_session_manager
    ):
        """测试首次推荐"""
        # Mock session_manager.get_or_create_session
        mock_session_manager.get_or_create_session.return_value = {
            "session_id": "sess_123",
            "user_id": "user_123",
            "conversation_id": "conv_456",
            "last_keyword": None,
            "excluded_restaurant_ids": [],
            "user_location": {"lat": 39.9042, "lng": 116.4074}
        }

        # Mock session_manager.update_keyword
        mock_session_manager.update_keyword.return_value = {
            "session_id": "sess_123",
            "last_keyword": "火锅",
            "excluded_restaurant_ids": []
        }

        response = client.post(
            "/api/recommend",
            json={
                "keyword": "火锅",
                "lat": 39.9042,
                "lng": 116.4074,
                "user_id": "user_123",
                "conversation_id": "conv_456"
            }
        )

        assert response.status_code == 200
        data = response.json()
        assert "restaurant" in data
        assert data["restaurant"]["name"] == "火锅A"  # 评分最高
        assert data["restaurant"]["location"] == {"lat": 39.9042, "lng": 116.4074}
        assert data["session_id"] == "sess_123"

        # 验证添加到排除列表
        mock_session_manager.add_excluded_restaurant.assert_called_once_with(
            session_id="sess_123",
            restaurant_id="rest_1"
        )

    def test_change_one_same_keyword(
        self,
        mock_map_service,
        mock_llm_service,
        mock_ranking_service,
        mock_session_manager
    ):
        """测试"换一个"（相同 keyword）"""
        # Mock session_manager.get_or_create_session
        mock_session_manager.get_or_create_session.return_value = {
            "session_id": "sess_123",
            "user_id": "user_123",
            "conversation_id": "conv_456",
            "last_keyword": "火锅",
            "excluded_restaurant_ids": ["rest_1"],
            "user_location": {"lat": 39.9042, "lng": 116.4074}
        }

        # Mock session_manager.update_keyword
        mock_session_manager.update_keyword.return_value = {
            "session_id": "sess_123",
            "last_keyword": "火锅",
            "excluded_restaurant_ids": ["rest_1"]  # 保留排除列表
        }

        response = client.post(
            "/api/recommend",
            json={
                "keyword": "火锅",
                "lat": 39.9042,
                "lng": 116.4074,
                "session_id": "sess_123"
            }
        )

        assert response.status_code == 200
        data = response.json()
        # 应该推荐火锅B（火锅A 被排除）
        assert data["restaurant"]["name"] == "火锅B"

        # 验证添加到排除列表
        mock_session_manager.add_excluded_restaurant.assert_called_once_with(
            session_id="sess_123",
            restaurant_id="rest_2"
        )

    def test_change_keyword_clears_excluded(
        self,
        mock_map_service,
        mock_llm_service,
        mock_ranking_service,
        mock_session_manager
    ):
        """测试换 keyword 清空排除列表"""
        # Mock session_manager.get_or_create_session
        mock_session_manager.get_or_create_session.return_value = {
            "session_id": "sess_123",
            "user_id": "user_123",
            "conversation_id": "conv_456",
            "last_keyword": "火锅",
            "excluded_restaurant_ids": ["rest_1", "rest_2"],
            "user_location": {"lat": 39.9042, "lng": 116.4074}
        }

        # Mock session_manager.update_keyword（keyword 变化，清空排除列表）
        mock_session_manager.update_keyword.return_value = {
            "session_id": "sess_123",
            "last_keyword": "日料",
            "excluded_restaurant_ids": []  # 清空
        }

        response = client.post(
            "/api/recommend",
            json={
                "keyword": "日料",
                "lat": 39.9042,
                "lng": 116.4074,
                "session_id": "sess_123"
            }
        )

        assert response.status_code == 200
        data = response.json()
        # 应该推荐火锅A（排除列表已清空）
        assert data["restaurant"]["name"] == "火锅A"

    def test_all_restaurants_excluded(
        self,
        mock_map_service,
        mock_llm_service,
        mock_ranking_service,
        mock_session_manager
    ):
        """测试所有餐厅都被排除"""
        # Mock session_manager.get_or_create_session
        mock_session_manager.get_or_create_session.return_value = {
            "session_id": "sess_123",
            "user_id": "user_123",
            "conversation_id": "conv_456",
            "last_keyword": "火锅",
            "excluded_restaurant_ids": ["rest_1", "rest_2", "rest_3"],  # 全部排除
            "user_location": {"lat": 39.9042, "lng": 116.4074}
        }

        # Mock session_manager.update_keyword
        mock_session_manager.update_keyword.return_value = {
            "session_id": "sess_123",
            "last_keyword": "火锅",
            "excluded_restaurant_ids": ["rest_1", "rest_2", "rest_3"]
        }

        response = client.post(
            "/api/recommend",
            json={
                "keyword": "火锅",
                "lat": 39.9042,
                "lng": 116.4074,
                "session_id": "sess_123"
            }
        )

        assert response.status_code == 404
        data = response.json()
        assert "都推荐过啦" in data["detail"]
        assert "换个类型" in data["detail"]

    def test_no_restaurants_found(
        self,
        mock_map_service,
        mock_llm_service,
        mock_ranking_service,
        mock_session_manager
    ):
        """测试附近没有餐厅"""
        # Mock search_nearby_restaurants 返回空列表
        mock_map_service.search_nearby_restaurants.return_value = []

        response = client.post(
            "/api/recommend",
            json={
                "keyword": "火锅",
                "lat": 39.9042,
                "lng": 116.4074,
                "user_id": "user_123",
                "conversation_id": "conv_456"
            }
        )

        assert response.status_code == 404
        data = response.json()
        assert "没有找到" in data["detail"]


class TestSessionAutoRefresh:
    """测试 Session 自动刷新"""

    def test_session_ttl_refreshed_on_each_request(
        self,
        mock_map_service,
        mock_llm_service,
        mock_ranking_service,
        mock_session_manager
    ):
        """测试每次请求都刷新 TTL"""
        mock_session_manager.get_or_create_session.return_value = {
            "session_id": "sess_123",
            "user_id": "user_123",
            "conversation_id": "conv_456",
            "last_keyword": None,
            "excluded_restaurant_ids": [],
            "user_location": {"lat": 39.9042, "lng": 116.4074}
        }

        mock_session_manager.update_keyword.return_value = {
            "session_id": "sess_123",
            "last_keyword": "火锅",
            "excluded_restaurant_ids": []
        }

        # 连续请求 3 次
        for _ in range(3):
            response = client.post(
                "/api/recommend",
                json={
                    "keyword": "火锅",
                    "lat": 39.9042,
                    "lng": 116.4074,
                    "session_id": "sess_123"
                }
            )
            assert response.status_code == 200

        # 验证 get_or_create_session 被调用了 3 次（每次都会刷新 TTL）
        assert mock_session_manager.get_or_create_session.call_count == 3


class TestBackwardCompatibility:
    """测试向后兼容性"""

    def test_optional_session_id(
        self,
        mock_map_service,
        mock_llm_service,
        mock_ranking_service,
        mock_session_manager
    ):
        """测试 session_id 为可选参数"""
        mock_session_manager.get_or_create_session.return_value = {
            "session_id": "sess_new",
            "user_id": "user_123",
            "conversation_id": "conv_456",
            "last_keyword": None,
            "excluded_restaurant_ids": [],
            "user_location": {"lat": 39.9042, "lng": 116.4074}
        }

        mock_session_manager.update_keyword.return_value = {
            "session_id": "sess_new",
            "last_keyword": "火锅",
            "excluded_restaurant_ids": []
        }

        # 不传 session_id
        response = client.post(
            "/api/recommend",
            json={
                "keyword": "火锅",
                "lat": 39.9042,
                "lng": 116.4074,
                "user_id": "user_123",
                "conversation_id": "conv_456"
            }
        )

        assert response.status_code == 200
        data = response.json()
        assert data["session_id"] == "sess_new"

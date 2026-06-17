from datetime import datetime
from types import SimpleNamespace

from bson import ObjectId
from fastapi.testclient import TestClient

from api.chat import get_database as chat_get_database
from api.user import get_database as user_get_database
from main import app
from middleware.jwt_auth import create_access_token


class FakeUsersCollection:
    def __init__(self, docs):
        self.docs = docs

    async def find_one(self, query):
        queries = query.get("$or", [query])
        for item in queries:
            for doc in self.docs:
                if "_id" in item and doc.get("_id") == item["_id"]:
                    return dict(doc)
                if "openid" in item and doc.get("openid") == item["openid"]:
                    return dict(doc)
        return None


def test_user_profile_route_requires_auth_instead_of_404():
    client = TestClient(app)

    response = client.get("/api/user/profile")

    assert response.status_code == 403
    assert response.json()["detail"] == "Not authenticated"


def test_user_profile_returns_current_user():
    user_id = ObjectId()
    fake_db = SimpleNamespace(
        users=FakeUsersCollection([
            {
                "_id": user_id,
                "openid": "openid_profile_123",
                "nickname": "画像用户",
                "avatar": "https://example.com/avatar.png",
                "taste_preferences": {
                    "favorite_categories": ["火锅"],
                    "avoid_categories": [],
                    "spicy_level": "medium",
                    "price_range": [30, 100],
                    "distance_tolerance": 2000,
                },
                "current_status": {
                    "health_goal": "减肥",
                    "diet_restriction": ["低油"],
                    "expires_at": datetime(2026, 7, 1, 12, 0, 0),
                    "note": "少吃夜宵",
                },
                "stats": {
                    "total_recommendations": 3,
                    "accepted_count": 2,
                    "acceptance_rate": 0.67,
                    "most_visited_category": "火锅",
                },
                "created_at": datetime(2026, 6, 1, 9, 0, 0),
                "last_active_at": datetime(2026, 6, 15, 9, 0, 0),
            }
        ])
    )
    app.dependency_overrides[user_get_database] = lambda: fake_db

    try:
        token = create_access_token(
            user_id=str(user_id),
            openid="openid_profile_123",
        )
        client = TestClient(app)
        response = client.get(
            "/api/user/profile",
            headers={"Authorization": f"Bearer {token}"},
        )
    finally:
        app.dependency_overrides.pop(user_get_database, None)

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(user_id)
    assert data["openid"] == "openid_profile_123"
    assert data["nickname"] == "画像用户"
    assert data["user"]["nickname"] == "画像用户"
    assert data["taste_preferences"]["favorite_categories"] == ["火锅"]
    assert data["current_status"]["health_goal"] == "减肥"
    assert data["stats"]["total_recommendations"] == 3


def test_chat_uses_registered_database_dependency():
    user_id = ObjectId()
    fake_db = SimpleNamespace(
        users=FakeUsersCollection([
            {
                "_id": user_id,
                "openid": "openid_chat_123",
                "nickname": "聊天用户",
                "avatar": "",
                "created_at": datetime(2026, 6, 1, 9, 0, 0),
                "last_active_at": datetime(2026, 6, 15, 9, 0, 0),
            }
        ])
    )
    app.dependency_overrides[user_get_database] = lambda: fake_db
    app.dependency_overrides[chat_get_database] = lambda: fake_db

    try:
        token = create_access_token(
            user_id=str(user_id),
            openid="openid_chat_123",
        )
        client = TestClient(app)
        response = client.post(
            "/api/chat",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "conversation_id": "conv_test",
                "message": "想吃火锅",
            },
        )
    finally:
        app.dependency_overrides.pop(user_get_database, None)
        app.dependency_overrides.pop(chat_get_database, None)

    assert response.status_code == 200
    data = response.json()
    assert data["type"] == "question"
    assert "位置" in data["message"]

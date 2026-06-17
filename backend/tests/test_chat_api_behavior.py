from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from bson import ObjectId
from fastapi.testclient import TestClient

from api.chat import get_database as chat_get_database
from api.user import get_database as user_get_database
from main import app
from middleware.jwt_auth import create_access_token
from models.conversation import ConflictDetection, IntentAnalysis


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


def build_fake_db():
    user_id = ObjectId()
    fake_db = SimpleNamespace(
        users=FakeUsersCollection([
            {
                "_id": user_id,
                "openid": "openid_chat_behavior",
                "nickname": "测试聊天用户",
                "avatar": "",
                "taste_preferences": {
                    "favorite_categories": [],
                    "avoid_categories": [],
                    "spicy_level": "medium",
                    "price_range": [30, 100],
                    "distance_tolerance": 2000,
                },
                "current_status": {
                    "health_goal": None,
                    "diet_restriction": [],
                    "expires_at": None,
                    "note": "",
                },
                "stats": {
                    "total_recommendations": 0,
                    "accepted_count": 0,
                    "acceptance_rate": 0.0,
                    "most_visited_category": "",
                },
                "created_at": datetime(2026, 6, 1, 9, 0, 0),
                "last_active_at": datetime(2026, 6, 16, 9, 0, 0),
            }
        ])
    )
    return fake_db, user_id


def post_chat(message: str, intent_analysis: IntentAnalysis, session=None):
    fake_db, user_id = build_fake_db()
    app.dependency_overrides[user_get_database] = lambda: fake_db
    app.dependency_overrides[chat_get_database] = lambda: fake_db

    try:
        token = create_access_token(
            user_id=str(user_id),
            openid="openid_chat_behavior",
        )

        with patch("api.chat.llm_service.analyze_intent", AsyncMock(return_value=intent_analysis)), \
             patch("api.chat.conflict_handler.check_conflict", Mock(return_value=None)), \
             patch("api.chat.save_conversation_message", AsyncMock()), \
             patch("api.chat.generate_chat_response", AsyncMock(return_value="只是随便聊聊")), \
             patch("api.chat.redis_client.get_session", Mock(return_value=session)), \
             patch("api.chat.redis_client.set_session", Mock()):
            client = TestClient(app)
            response = client.post(
                "/api/chat",
                headers={"Authorization": f"Bearer {token}"},
                json={
                    "conversation_id": "conv_behavior_test",
                    "message": message,
                    "location": {
                        "lat": 39.9042,
                        "lng": 116.4074,
                    },
                },
            )
    finally:
        app.dependency_overrides.pop(user_get_database, None)
        app.dependency_overrides.pop(chat_get_database, None)

    return response


def test_chat_intent_does_not_include_random_wheel_actions():
    response = post_chat(
        message="今天加班好累",
        intent_analysis=IntentAnalysis(
            intent="chat",
            keyword=None,
            is_explicit_request=False,
            conflict_detected=ConflictDetection(),
            emotion="tired",
            response_tone="empathetic",
        ),
    )

    assert response.status_code == 200
    data = response.json()
    assert data["type"] == "chat"
    assert data["message"] == "只是随便聊聊"
    assert data["actions"] == []


def test_explicit_random_request_returns_random_wheel_action():
    response = post_chat(
        message="帮我随机吃点吧",
        intent_analysis=IntentAnalysis(
            intent="recommendation",
            keyword=None,
            is_explicit_request=False,
            conflict_detected=ConflictDetection(),
            emotion="neutral",
            response_tone="casual",
        ),
    )

    assert response.status_code == 200
    data = response.json()
    assert data["type"] == "question"
    assert any(action["action"] == "random_wheel" for action in data["actions"])


def test_vague_decision_without_keyword_returns_random_wheel_action():
    response = post_chat(
        message="今天吃什么好",
        intent_analysis=IntentAnalysis(
            intent="recommendation",
            keyword=None,
            is_explicit_request=False,
            conflict_detected=ConflictDetection(),
            emotion="neutral",
            response_tone="casual",
        ),
    )

    assert response.status_code == 200
    data = response.json()
    assert data["type"] == "question"
    assert any(action["action"] == "random_wheel" for action in data["actions"])


def test_change_without_history_asks_for_specific_type_without_random_wheel():
    response = post_chat(
        message="换一个",
        intent_analysis=IntentAnalysis(
            intent="change",
            keyword=None,
            is_explicit_request=False,
            conflict_detected=ConflictDetection(),
            emotion="neutral",
            response_tone="casual",
        ),
        session=None,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["type"] == "question"
    assert "具体类型" in data["message"]
    assert data["actions"] == []

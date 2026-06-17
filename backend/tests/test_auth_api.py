from types import SimpleNamespace
from unittest.mock import AsyncMock

from bson import ObjectId
from fastapi.testclient import TestClient

from main import app


class FakeCollection:
    def __init__(self):
        self.docs = []

    async def find_one(self, query):
        for doc in self.docs:
            if "_id" in query and doc.get("_id") == query["_id"]:
                return dict(doc)
            if "openid" in query and doc.get("openid") == query["openid"]:
                return dict(doc)
        return None

    async def insert_one(self, doc):
        saved = dict(doc)
        inserted_id = saved.get("_id") or ObjectId()
        saved["_id"] = inserted_id
        self.docs.append(saved)
        return SimpleNamespace(inserted_id=inserted_id)

    async def update_one(self, query, update):
        for doc in self.docs:
            if "_id" in query and doc.get("_id") == query["_id"]:
                doc.update(update.get("$set", {}))
                break
        return SimpleNamespace(modified_count=1)


def test_wechat_login_creates_user_and_conversation(monkeypatch):
    users = FakeCollection()
    conversations = FakeCollection()
    fake_db = SimpleNamespace(users=users, conversations=conversations)

    monkeypatch.setattr(
        "api.auth.get_wechat_openid",
        AsyncMock(
            return_value={
                "openid": "openid_test_123",
                "session_key": "session_test_123",
            }
        ),
    )
    monkeypatch.setattr("api.auth.get_database", lambda: fake_db)

    client = TestClient(app)
    response = client.post(
        "/api/auth/login",
        json={
            "code": "wx_code",
            "nickname": "测试用户",
            "avatar": "https://example.com/avatar.png",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["token"]
    assert data["is_new_user"] is True
    assert data["user"]["openid"] == "openid_test_123"
    assert data["user"]["nickname"] == "测试用户"
    assert data["conversation_id"].startswith("conv_")
    assert data["session_id"].startswith("sess_")
    assert len(users.docs) == 1
    assert len(conversations.docs) == 1

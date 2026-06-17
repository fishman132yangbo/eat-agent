from datetime import datetime
import uuid
import httpx
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from config import settings
from middleware.jwt_auth import create_access_token
from utils.database import get_database
from models.user import User, UserInDB
from bson import ObjectId

router = APIRouter()


class WeChatLoginRequest(BaseModel):
    """微信登录请求"""
    code: str
    nickname: str = ""
    avatar: str = ""


class WeChatLoginResponse(BaseModel):
    """微信登录响应"""
    token: str
    user: dict
    conversation_id: str
    session_id: str
    is_new_user: bool


async def get_wechat_openid(code: str) -> dict:
    """
    通过微信 code 换取 openid 和 session_key

    Args:
        code: 微信登录凭证

    Returns:
        包含 openid 和 session_key 的字典

    Raises:
        HTTPException: 微信 API 调用失败
    """
    url = "https://api.weixin.qq.com/sns/jscode2session"
    params = {
        "appid": settings.wechat_app_id,
        "secret": settings.wechat_app_secret,
        "js_code": code,
        "grant_type": "authorization_code"
    }

    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(url, params=params, timeout=10.0)
            data = response.json()

            if "errcode" in data and data["errcode"] != 0:
                raise HTTPException(
                    status_code=400,
                    detail=f"微信登录失败: {data.get('errmsg', '未知错误')}"
                )

            if "openid" not in data:
                raise HTTPException(
                    status_code=400,
                    detail="微信登录失败: 未返回 openid"
                )

            return {
                "openid": data["openid"],
                "session_key": data.get("session_key", "")
            }

        except httpx.TimeoutException:
            raise HTTPException(
                status_code=504,
                detail="微信服务器响应超时"
            )
        except httpx.RequestError as e:
            raise HTTPException(
                status_code=503,
                detail=f"微信服务器连接失败: {str(e)}"
            )


@router.post("/auth/login", response_model=WeChatLoginResponse)
async def wechat_login(request: WeChatLoginRequest):
    """
    微信小程序登录

    流程:
    1. 接收微信 code
    2. 调用微信 API 获取 openid
    3. 查询或创建用户
    4. 生成 JWT token
    5. 生成 conversation_id 和 session_id
    6. 返回认证信息

    Args:
        request: 登录请求，包含 code 和用户信息

    Returns:
        登录响应，包含 token、用户信息、conversation_id、session_id

    Raises:
        HTTPException: 登录失败
    """
    # 1. 获取 openid
    wechat_data = await get_wechat_openid(request.code)
    openid = wechat_data["openid"]
    session_key = wechat_data["session_key"]

    # 2. 获取数据库
    db = get_database()
    users_collection = db.users
    conversations_collection = db.conversations

    # 3. 查询或创建用户
    user_doc = await users_collection.find_one({"openid": openid})

    is_new_user = False
    if user_doc:
        # 已有用户，更新信息
        user_id = str(user_doc["_id"])

        # 更新最后活跃时间和 session_key
        update_data = {
            "last_active_at": datetime.utcnow(),
            "session_key": session_key
        }

        # 如果提供了新的昵称和头像，则更新
        if request.nickname:
            update_data["nickname"] = request.nickname
        if request.avatar:
            update_data["avatar"] = request.avatar

        await users_collection.update_one(
            {"_id": ObjectId(user_id)},
            {"$set": update_data}
        )

        # 重新获取更新后的用户
        user_doc = await users_collection.find_one({"_id": ObjectId(user_id)})

    else:
        # 新用户，创建记录
        is_new_user = True
        new_user = User(
            openid=openid,
            session_key=session_key,
            nickname=request.nickname or "微信用户",
            avatar=request.avatar or ""
        )

        result = await users_collection.insert_one(new_user.model_dump(by_alias=True, exclude={"id"}))
        user_id = str(result.inserted_id)

        # 获取新创建的用户
        user_doc = await users_collection.find_one({"_id": result.inserted_id})

    # 4. 生成 JWT token
    token = create_access_token(user_id=user_id, openid=openid)

    # 5. 生成 conversation_id
    conversation_id = f"conv_{uuid.uuid4().hex}"

    # 创建对话记录
    conversation_doc = {
        "conversation_id": conversation_id,
        "user_id": ObjectId(user_id),
        "messages": [],
        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow()
    }
    await conversations_collection.insert_one(conversation_doc)

    # 6. 生成 session_id
    session_id = f"sess_{uuid.uuid4().hex}"

    # 7. 将用户文档转换为响应格式
    user_response = {
        "id": user_id,
        "openid": user_doc["openid"],
        "nickname": user_doc.get("nickname", ""),
        "avatar": user_doc.get("avatar", ""),
        "taste_preferences": user_doc.get("taste_preferences", {}),
        "current_status": user_doc.get("current_status", {}),
        "stats": user_doc.get("stats", {}),
        "created_at": user_doc.get("created_at").isoformat() if user_doc.get("created_at") else None,
        "last_active_at": user_doc.get("last_active_at").isoformat() if user_doc.get("last_active_at") else None
    }

    return WeChatLoginResponse(
        token=token,
        user=user_response,
        conversation_id=conversation_id,
        session_id=session_id,
        is_new_user=is_new_user
    )

from datetime import datetime, timedelta
from typing import Optional
import jwt
from fastapi import HTTPException, Security
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from config import settings
from models.user import User

security = HTTPBearer()


def create_access_token(user_id: str, openid: str) -> str:
    """
    生成 JWT token

    Args:
        user_id: 用户 ID
        openid: 微信 openid

    Returns:
        JWT token 字符串
    """
    expire = datetime.utcnow() + timedelta(hours=settings.jwt_expire_hours)
    payload = {
        "sub": user_id,
        "openid": openid,
        "exp": expire,
        "iat": datetime.utcnow()
    }
    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return token


def decode_access_token(token: str) -> dict:
    """
    解码 JWT token

    Args:
        token: JWT token 字符串

    Returns:
        解码后的 payload

    Raises:
        HTTPException: token 无效或过期
    """
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm]
        )
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=401,
            detail="Token 已过期"
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=401,
            detail="无效的 Token"
        )


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Security(security)
) -> dict:
    """
    从 JWT token 中获取当前用户信息

    用于 FastAPI 依赖注入

    Args:
        credentials: HTTP Bearer 凭证

    Returns:
        用户信息字典，包含 user_id 和 openid

    Raises:
        HTTPException: token 无效或缺失
    """
    token = credentials.credentials
    payload = decode_access_token(token)

    user_id = payload.get("sub")
    openid = payload.get("openid")

    if not user_id or not openid:
        raise HTTPException(
            status_code=401,
            detail="无效的认证信息"
        )

    return {
        "user_id": user_id,
        "openid": openid
    }


async def get_optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Security(security)
) -> Optional[dict]:
    """
    可选的用户认证（不强制要求 token）

    用于某些允许匿名访问的接口

    Args:
        credentials: HTTP Bearer 凭证（可选）

    Returns:
        用户信息字典或 None
    """
    if not credentials:
        return None

    try:
        return await get_current_user(credentials)
    except HTTPException:
        return None

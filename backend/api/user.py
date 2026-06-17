"""
用户画像 API
参考 PRD_v2.0.md 第二.1节、第六.2节
"""
from datetime import datetime, timedelta
from typing import Any, Dict, Optional, List
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from models.user import User, TastePreferences, CurrentStatus, UserStats
from middleware.jwt_auth import get_current_user as get_token_user
from utils.database import get_database

router = APIRouter(prefix="/user", tags=["user"])


# ==================== Request/Response Models ====================

class PreferencesUpdateRequest(BaseModel):
    """更新口味偏好请求"""
    favorite_categories: Optional[List[str]] = Field(None, description="喜欢的类型")
    avoid_categories: Optional[List[str]] = Field(None, description="不喜欢的类型")
    spicy_level: Optional[str] = Field(None, description="辣度偏好")
    price_range: Optional[List[int]] = Field(None, description="价格区间")
    distance_tolerance: Optional[int] = Field(None, description="距离容忍度（米）")


class StatusUpdateRequest(BaseModel):
    """更新健康目标请求"""
    health_goal: Optional[str] = Field(None, description="健康目标: 减肥/增肌/养生")
    diet_restriction: Optional[List[str]] = Field(None, description="饮食限制")
    duration_days: Optional[int] = Field(None, description="持续天数")
    note: Optional[str] = Field(None, description="用户备注")


class UserProfileResponse(BaseModel):
    """用户画像响应"""
    id: str
    openid: str
    nickname: str
    avatar: str
    created_at: Optional[str] = None
    last_active_at: Optional[str] = None
    user: dict
    taste_preferences: TastePreferences
    current_status: CurrentStatus
    stats: dict


async def get_current_user_document(
    token_user: dict = Depends(get_token_user),
    db=Depends(get_database),
) -> Dict[str, Any]:
    """根据 JWT 中的用户信息加载 MongoDB 用户文档。"""
    user_id = token_user.get("user_id")
    openid = token_user.get("openid")

    queries = []
    if user_id and ObjectId.is_valid(user_id):
        queries.append({"_id": ObjectId(user_id)})
    if openid:
        queries.append({"openid": openid})

    if not queries:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="无效的认证信息"
        )

    query = queries[0] if len(queries) == 1 else {"$or": queries}
    user_doc = await db.users.find_one(query)

    if not user_doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在，请重新登录"
        )

    return user_doc


def format_datetime(value: Any) -> Optional[str]:
    """将 MongoDB datetime 转成前端可直接使用的字符串。"""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)


def build_user_profile_response(user_doc: Dict[str, Any]) -> UserProfileResponse:
    user_id = str(user_doc.get("_id", ""))
    created_at = format_datetime(user_doc.get("created_at"))
    last_active_at = format_datetime(user_doc.get("last_active_at"))
    taste_preferences = user_doc.get("taste_preferences") or TastePreferences().model_dump()
    current_status = user_doc.get("current_status") or CurrentStatus().model_dump()
    stats = user_doc.get("stats") or UserStats().model_dump()

    user = {
        "id": user_id,
        "openid": user_doc.get("openid", ""),
        "nickname": user_doc.get("nickname", ""),
        "avatar": user_doc.get("avatar", ""),
        "created_at": created_at,
        "last_active_at": last_active_at,
    }

    return UserProfileResponse(
        id=user_id,
        openid=user["openid"],
        nickname=user["nickname"],
        avatar=user["avatar"],
        created_at=created_at,
        last_active_at=last_active_at,
        user=user,
        taste_preferences=taste_preferences,
        current_status=current_status,
        stats=stats,
    )


def build_user_model_from_document(user_doc: Dict[str, Any]) -> User:
    """将 MongoDB 用户文档转换为业务服务期望的 User 对象。"""
    user_data = dict(user_doc)
    user_data.pop("_id", None)
    return User(**user_data)


# ==================== API Endpoints ====================

@router.get("/profile", response_model=UserProfileResponse)
async def get_user_profile(current_user: Dict[str, Any] = Depends(get_current_user_document)):
    """
    获取用户画像

    返回：
    - 用户基础信息
    - 口味偏好（永久）
    - 当前状态（临时）
    - 统计数据
    """
    return build_user_profile_response(current_user)


@router.post("/preferences")
async def update_preferences(
    request: PreferencesUpdateRequest,
    current_user: Dict[str, Any] = Depends(get_current_user_document),
    db=Depends(get_database),
):
    """
    更新口味偏好（永久）

    只更新提供的字段，未提供的字段保持不变
    """
    update_data = {}

    # 构建更新字段
    if request.favorite_categories is not None:
        update_data["taste_preferences.favorite_categories"] = request.favorite_categories

    if request.avoid_categories is not None:
        update_data["taste_preferences.avoid_categories"] = request.avoid_categories

    if request.spicy_level is not None:
        # 验证辣度值
        valid_levels = ["none", "mild", "medium", "hot", "extra_hot"]
        if request.spicy_level not in valid_levels:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"spicy_level 必须是以下值之一: {', '.join(valid_levels)}"
            )
        update_data["taste_preferences.spicy_level"] = request.spicy_level

    if request.price_range is not None:
        if len(request.price_range) != 2 or request.price_range[0] > request.price_range[1]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="price_range 必须是 [最小值, 最大值] 格式"
            )
        update_data["taste_preferences.price_range"] = request.price_range

    if request.distance_tolerance is not None:
        if request.distance_tolerance < 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="distance_tolerance 必须大于 0"
            )
        update_data["taste_preferences.distance_tolerance"] = request.distance_tolerance

    # 更新数据库
    if update_data:
        update_data["last_active_at"] = datetime.utcnow()

        result = await db.users.update_one(
            {"openid": current_user["openid"]},
            {"$set": update_data}
        )

        if result.modified_count == 0:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="更新失败"
            )

    return {
        "success": True,
        "message": "口味偏好更新成功",
        "updated_fields": list(update_data.keys())
    }


@router.post("/status")
async def update_status(
    request: StatusUpdateRequest,
    current_user: Dict[str, Any] = Depends(get_current_user_document),
    db=Depends(get_database),
):
    """
    更新当前状态（临时健康目标）

    设置健康目标和饮食限制，支持自动过期
    """
    update_data = {}

    # 健康目标
    if request.health_goal is not None:
        valid_goals = ["减肥", "增肌", "养生", None]
        if request.health_goal and request.health_goal not in valid_goals[:-1]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"health_goal 必须是以下值之一: {', '.join([g for g in valid_goals if g])}"
            )
        update_data["current_status.health_goal"] = request.health_goal

    # 饮食限制
    if request.diet_restriction is not None:
        update_data["current_status.diet_restriction"] = request.diet_restriction

    # 计算过期时间
    if request.duration_days is not None:
        if request.duration_days <= 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="duration_days 必须大于 0"
            )
        expires_at = datetime.utcnow() + timedelta(days=request.duration_days)
        update_data["current_status.expires_at"] = expires_at

    # 备注
    if request.note is not None:
        update_data["current_status.note"] = request.note

    # 如果清空健康目标，也清空相关字段
    if request.health_goal == "" or request.health_goal is None:
        update_data["current_status.health_goal"] = None
        update_data["current_status.diet_restriction"] = []
        update_data["current_status.expires_at"] = None
        update_data["current_status.note"] = ""

    # 更新数据库
    if update_data:
        update_data["last_active_at"] = datetime.utcnow()

        result = await db.users.update_one(
            {"openid": current_user["openid"]},
            {"$set": update_data}
        )

        if result.modified_count == 0:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="更新失败"
            )

    return {
        "success": True,
        "message": "健康目标更新成功",
        "current_status": {
            "health_goal": request.health_goal,
            "diet_restriction": request.diet_restriction,
            "expires_at": update_data.get("current_status.expires_at").isoformat() if "current_status.expires_at" in update_data else None,
            "note": request.note
        }
    }


@router.delete("/status")
async def clear_status(
    current_user: Dict[str, Any] = Depends(get_current_user_document),
    db=Depends(get_database),
):
    """
    清空当前状态

    用于用户主动取消健康目标，或系统自动清理过期状态
    """
    update_data = {
        "current_status.health_goal": None,
        "current_status.diet_restriction": [],
        "current_status.expires_at": None,
        "current_status.note": "",
        "last_active_at": datetime.utcnow()
    }

    result = await db.users.update_one(
        {"openid": current_user["openid"]},
        {"$set": update_data}
    )

    if result.modified_count == 0:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="清空失败"
        )

    return {
        "success": True,
        "message": "健康目标已清空"
    }


@router.get("/status/check-expiration")
async def check_status_expiration(
    current_user: Dict[str, Any] = Depends(get_current_user_document),
    db=Depends(get_database),
):
    """
    检查状态是否过期

    返回：
    - is_expired: 是否过期
    - days_since_expiration: 过期天数（负数表示未过期）
    - should_prompt: 是否需要提示用户（7天内过期）
    """
    current_status = current_user.get("current_status") or {}
    expires_at = current_status.get("expires_at")

    if not expires_at:
        return {
            "is_expired": False,
            "has_status": False,
            "message": "当前没有设置健康目标"
        }

    now = datetime.utcnow()
    if isinstance(expires_at, str):
        expires_at = datetime.fromisoformat(expires_at)
    days_since = (now - expires_at).days

    is_expired = now > expires_at
    should_prompt = 0 <= days_since <= 7  # 7天内过期需要提示
    should_auto_clear = days_since > 30    # 30天后自动清空

    # 自动清空（30天后）
    if should_auto_clear:
        await db.users.update_one(
            {"openid": current_user["openid"]},
            {"$set": {
                "current_status.health_goal": None,
                "current_status.diet_restriction": [],
                "current_status.expires_at": None,
                "current_status.note": "",
                "last_active_at": now
            }}
        )
        return {
            "is_expired": True,
            "auto_cleared": True,
            "message": "健康目标已自动清空（过期超过30天）"
        }

    return {
        "is_expired": is_expired,
        "has_status": True,
        "days_since_expiration": days_since,
        "should_prompt": should_prompt,
        "expires_at": expires_at.isoformat(),
        "health_goal": current_status.get("health_goal"),
        "message": "健康目标已过期，请确认是否继续" if should_prompt else "健康目标有效"
    }

"""
使用示例：演示如何使用 MongoDB 和 Redis 数据模型

运行前请确保：
1. MongoDB 运行在 localhost:27017
2. Redis 运行在 localhost:6379
3. 安装依赖：pip install motor beanie redis
"""
import asyncio
from datetime import datetime, timedelta
from database import (
    # MongoDB
    MongoDB,
    User,
    TastePreferences,
    CurrentStatus,
    Conversation,
    Message,
    RecommendationHistory,
    # Redis
    RedisConnection,
    RecommendationSession,
    RecommendationSessionManager,
    # Init
    init_databases,
    close_databases
)


async def example_mongodb():
    """MongoDB 使用示例"""
    print("\n=== MongoDB 示例 ===\n")

    # 1. 创建用户
    print("1. 创建用户")
    user = User(
        openid="wx_test_001",
        nickname="测试用户",
        taste_preferences=TastePreferences(
            favorite_categories=["火锅", "日料"],
            avoid_categories=["西餐"],
            spicy_level="medium",
            price_range=[30, 100],
            distance_tolerance=2000
        ),
        current_status=CurrentStatus(
            health_goal="减肥",
            diet_restriction=["低油", "少盐"],
            expires_at=datetime.utcnow() + timedelta(days=14)
        )
    )
    await user.insert()
    print(f"✅ 用户创建成功: {user.nickname} (ID: {user.id})")

    # 2. 查询用户
    print("\n2. 查询用户")
    found_user = await User.find_one(User.openid == "wx_test_001")
    print(f"✅ 找到用户: {found_user.nickname}")
    print(f"   喜欢: {found_user.taste_preferences.favorite_categories}")
    print(f"   健康目标: {found_user.current_status.health_goal}")

    # 3. 创建对话
    print("\n3. 创建对话")
    conversation = Conversation(
        conversation_id="conv_test_001",
        user_id=str(user.id),
        messages=[
            Message(
                role="user",
                content="今天吃什么",
                intent="recommendation"
            ),
            Message(
                role="assistant",
                content="根据你的口味，推荐火锅还是日料？",
                intent="clarification"
            )
        ]
    )
    await conversation.insert()
    print(f"✅ 对话创建成功: {conversation.conversation_id}")
    print(f"   消息数: {len(conversation.messages)}")

    # 4. 添加消息到对话
    print("\n4. 添加消息到对话")
    conversation.messages.append(Message(
        role="user",
        content="推荐火锅",
        intent="recommendation"
    ))
    conversation.updated_at = datetime.utcnow()
    await conversation.save()
    print(f"✅ 消息已添加，当前消息数: {len(conversation.messages)}")

    # 5. 记录推荐历史
    print("\n5. 记录推荐历史")
    history = RecommendationHistory(
        user_id=str(user.id),
        restaurant_id="poi_001",
        restaurant_name="海底捞火锅",
        category="火锅",
        location={"lat": 39.9042, "lng": 116.4074},
        visited=True,
        rating_given=5,
        feedback="很好吃！"
    )
    await history.insert()
    print(f"✅ 推荐历史已记录: {history.restaurant_name}")

    # 6. 更新用户统计
    print("\n6. 更新用户统计")
    user.stats.total_recommendations += 1
    user.stats.accepted_count += 1
    user.stats.acceptance_rate = user.stats.accepted_count / user.stats.total_recommendations
    user.stats.most_visited_category = "火锅"
    user.last_active_at = datetime.utcnow()
    await user.save()
    print(f"✅ 统计已更新: 接受率 {user.stats.acceptance_rate:.2%}")


def example_redis():
    """Redis 使用示例"""
    print("\n=== Redis 示例 ===\n")

    # 初始化管理器
    manager = RecommendationSessionManager()

    # 1. 创建会话
    print("1. 创建推荐会话")
    session = RecommendationSession(
        session_id="sess_test_001",
        user_id="user_001",
        conversation_id="conv_test_001",
        last_keyword="火锅",
        user_location={"lat": 39.9042, "lng": 116.4074}
    )
    manager.create_session(session)
    print(f"✅ 会话创建成功: {session.session_id}")
    print(f"   TTL: {manager.get_ttl(session.session_id)} 秒")

    # 2. 获取会话
    print("\n2. 获取会话")
    retrieved = manager.get_session("sess_test_001")
    print(f"✅ 会话获取成功: {retrieved.session_id}")
    print(f"   关键词: {retrieved.last_keyword}")
    print(f"   排除列表: {retrieved.excluded_restaurant_ids}")

    # 3. 添加排除餐厅
    print("\n3. 添加排除餐厅")
    manager.add_excluded_restaurant("sess_test_001", "poi_001")
    manager.add_excluded_restaurant("sess_test_001", "poi_002")
    session = manager.get_session("sess_test_001")
    print(f"✅ 排除列表已更新: {session.excluded_restaurant_ids}")

    # 4. 更新关键词（保留排除列表）
    print("\n4. 更新关键词（保留排除列表）")
    manager.update_keyword("sess_test_001", "火锅", clear_excluded=False)
    session = manager.get_session("sess_test_001")
    print(f"✅ 关键词: {session.last_keyword}")
    print(f"   排除列表: {session.excluded_restaurant_ids}")

    # 5. 更新关键词（清空排除列表）
    print("\n5. 更新关键词（清空排除列表）")
    manager.update_keyword("sess_test_001", "日料", clear_excluded=True)
    session = manager.get_session("sess_test_001")
    print(f"✅ 关键词: {session.last_keyword}")
    print(f"   排除列表: {session.excluded_restaurant_ids}")

    # 6. 刷新 TTL
    print("\n6. 刷新 TTL")
    manager.refresh_ttl("sess_test_001")
    print(f"✅ TTL 已刷新: {manager.get_ttl('sess_test_001')} 秒")

    # 7. 检查会话状态
    print("\n7. 检查会话状态")
    print(f"   是否过期: {manager.is_expired('sess_test_001')}")
    print(f"   剩余 TTL: {manager.get_ttl('sess_test_001')} 秒")

    # 8. 删除会话
    print("\n8. 删除会话")
    manager.delete_session("sess_test_001")
    session = manager.get_session("sess_test_001")
    print(f"✅ 会话已删除: {session is None}")


async def main():
    """主函数"""
    print("=" * 60)
    print("MongoDB + Redis 数据模型使用示例")
    print("=" * 60)

    try:
        # 初始化数据库
        await init_databases(
            mongodb_uri="mongodb://localhost:27017",
            mongodb_name="what_to_eat_test",
            redis_host="localhost",
            redis_port=6379,
            redis_db=0
        )

        # 运行示例
        await example_mongodb()
        example_redis()

        print("\n" + "=" * 60)
        print("✅ 所有示例运行成功！")
        print("=" * 60)

    except Exception as e:
        print(f"\n❌ 错误: {e}")
        import traceback
        traceback.print_exc()

    finally:
        # 关闭数据库连接
        await close_databases()


if __name__ == "__main__":
    asyncio.run(main())

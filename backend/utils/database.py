from motor.motor_asyncio import AsyncIOMotorClient
from config import settings

# MongoDB 客户端
mongodb_client: AsyncIOMotorClient = None


async def connect_to_mongo():
    """连接到 MongoDB"""
    global mongodb_client
    mongodb_client = AsyncIOMotorClient(settings.mongodb_url)
    # 测试连接
    await mongodb_client.admin.command('ping')
    print(f"✅ 成功连接到 MongoDB: {settings.mongodb_db_name}")


async def close_mongo_connection():
    """关闭 MongoDB 连接"""
    global mongodb_client
    if mongodb_client:
        mongodb_client.close()
        print("✅ MongoDB 连接已关闭")


def get_database():
    """获取数据库实例"""
    return mongodb_client[settings.mongodb_db_name]

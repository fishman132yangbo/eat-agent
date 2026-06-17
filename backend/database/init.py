"""
数据库初始化和配置示例

使用方法：
1. 在 FastAPI 启动时调用 init_databases()
2. 在 FastAPI 关闭时调用 close_databases()

示例：
    from backend.database.init import init_databases, close_databases

    @app.on_event("startup")
    async def startup():
        await init_databases()

    @app.on_event("shutdown")
    async def shutdown():
        await close_databases()
"""
from .mongodb import MongoDB
from .redis import RedisConnection


async def init_databases(
    mongodb_uri: str = "mongodb://localhost:27017",
    mongodb_name: str = "what_to_eat",
    redis_host: str = "localhost",
    redis_port: int = 6379,
    redis_db: int = 0
):
    """
    初始化数据库连接

    Args:
        mongodb_uri: MongoDB 连接 URI
        mongodb_name: MongoDB 数据库名称
        redis_host: Redis 主机
        redis_port: Redis 端口
        redis_db: Redis 数据库编号
    """
    # 连接 MongoDB
    await MongoDB.connect(uri=mongodb_uri, database=mongodb_name)

    # 连接 Redis
    RedisConnection.connect(host=redis_host, port=redis_port, db=redis_db)


async def close_databases():
    """关闭数据库连接"""
    await MongoDB.close()
    RedisConnection.close()


__all__ = ["init_databases", "close_databases"]

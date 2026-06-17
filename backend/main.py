from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from api.chat import router as chat_router
from api.recommend import router as recommend_router
from api.auth import router as auth_router
from api.user import router as user_router
from config import settings
from utils.database import connect_to_mongo, close_mongo_connection


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时连接 MongoDB
    await connect_to_mongo()
    yield
    # 关闭时断开 MongoDB
    await close_mongo_connection()


app = FastAPI(
    title="今天吃什么 API",
    description="基于 AI 对话 + 地理位置的餐厅推荐服务",
    version="2.0.0",
    lifespan=lifespan
)

# CORS 配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins.split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(auth_router, prefix="/api", tags=["auth"])
app.include_router(chat_router, prefix="/api", tags=["chat"])
app.include_router(recommend_router, prefix="/api", tags=["recommend"])
app.include_router(user_router, prefix="/api")


@app.get("/")
async def root():
    return {
        "message": "今天吃什么 API",
        "version": "2.0.0",
        "status": "running"
    }


@app.get("/health")
async def health():
    """健康检查"""
    return {"status": "healthy"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)

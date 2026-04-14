"""FastAPI 主应用 - 床位暗池检测系统"""
import logging
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.config import get_config
from src.api.routes import beds, dark_pool, recommendations, dashboard


# 日志配置
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    config = get_config()
    logger.info(f"床位暗池检测系统启动，API 端口: {config.api_port}")
    logger.info(f"数据目录: {config.data_dir}")
    logger.info(f"暗池检测: {'启用' if config.enable_dark_pool_detection else '禁用'}")
    yield
    logger.info("床位暗池检测系统关闭")


# 创建 FastAPI 实例
app = FastAPI(
    title="床位暗池检测 API",
    description="床位供需「暗池」实时发现与急诊流转优化系统 API",
    version="1.0.0",
    lifespan=lifespan,
)

# 配置 CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(beds.router, prefix="/api", tags=["床位状态"])
app.include_router(dark_pool.router, prefix="/api", tags=["暗池分析"])
app.include_router(recommendations.router, prefix="/api", tags=["急诊流转建议"])
app.include_router(dashboard.router, prefix="/api", tags=["Web看板数据"])


@app.get("/health", tags=["健康检查"])
async def health_check():
    """
    健康检查端点

    返回系统运行状态和基本信息。
    """
    config = get_config()
    return {
        "status": "healthy",
        "service": "bed-dark-pool-detector",
        "version": "1.0.0",
        "timestamp": datetime.now().isoformat(),
        "config": {
            "api_port": config.api_port,
            "data_dir": config.data_dir,
            "dark_pool_detection": config.enable_dark_pool_detection,
            "refresh_interval_seconds": config.refresh_interval_seconds,
        },
    }

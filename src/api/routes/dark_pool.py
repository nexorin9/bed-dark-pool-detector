"""暗池分析结果 API 路由"""
import logging
from datetime import datetime
from typing import Dict, Any

from fastapi import APIRouter

from src.adapters.data_loader import DataLoader
from src.engine.availability_engine import AvailabilityEngine
from src.engine.dark_pool_detector import DarkPoolDetector

logger = logging.getLogger(__name__)

router = APIRouter()


def get_data_loader() -> DataLoader:
    """获取数据加载器实例"""
    return DataLoader()


@router.get("/dark-pool")
async def get_dark_pool() -> Dict[str, Any]:
    """
    获取暗池分析结果

    返回当前暗池检测结果，包括：
    - 各科室暗池评分、异常标记、gap beds
    - 全局暗池汇总（总暗池床位数、平均评分、异常科室数、整体严重程度）
    """
    try:
        loader = get_data_loader()
        all_data = loader.load_all()

        beds = all_data.get("beds", [])
        discharges = all_data.get("discharges", [])
        transfers = all_data.get("transfers", [])

        # 计算各科室床位可用性
        engine = AvailabilityEngine(beds, discharges, transfers)
        availability_results = engine.compute_all_depts()

        # 暗池检测
        detector = DarkPoolDetector(availability_results)
        dark_pool_results = detector.detect_as_dicts()
        summary = detector.get_summary()

        return {
            "status": "success",
            "timestamp": datetime.now().isoformat(),
            "summary": summary,
            "departments": dark_pool_results,
        }

    except Exception as e:
        logger.error(f"获取暗池分析结果失败: {e}")
        return {
            "status": "error",
            "message": str(e),
            "timestamp": datetime.now().isoformat(),
            "summary": {
                "total_gap_beds": 0,
                "avg_dark_pool_score": 0.0,
                "anomaly_dept_count": 0,
                "severity": "unknown",
                "total_depts": 0,
            },
            "departments": [],
        }

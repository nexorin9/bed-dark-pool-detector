"""床位状态 API 路由"""
import logging
from datetime import datetime
from typing import List, Dict, Any

from fastapi import APIRouter

from src.adapters.data_loader import DataLoader
from src.engine.availability_engine import AvailabilityEngine
from src.engine.dark_pool_detector import DarkPoolDetector
from src.models import DeptAvailability

logger = logging.getLogger(__name__)

router = APIRouter()


def get_data_loader() -> DataLoader:
    """获取数据加载器实例"""
    return DataLoader()


@router.get("/beds")
async def get_beds() -> Dict[str, Any]:
    """
    获取床位状态

    返回当前各科室床位状态，包括：
    - 名义可用床位（nominal_available）：状态为「可用」的床位数量
    - 实际可用床位（actual_available）：考虑约束条件后的真正可用床位
    - 暗池深度（gap_beds）：名义可用 - 实际可用，代表隐性不可用床位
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

        # 构建科室 -> 暗池结果的映射
        dark_pool_map = {r["dept"]: r for r in dark_pool_results}

        # 合并数据
        depts_data: List[Dict[str, Any]] = []
        for avail in availability_results:
            dept_name = avail["dept"]
            dark_pool_info = dark_pool_map.get(dept_name, {})

            depts_data.append({
                "dept": dept_name,
                "total": avail["total"],
                "nominal_available": avail["nominal_available"],
                "actual_available": avail["actual_available"],
                "gap_beds": dark_pool_info.get("gap_beds", 0),
                "dark_pool_score": dark_pool_info.get("dark_pool_score", 0.0),
                "anomaly_flag": dark_pool_info.get("anomaly_flag", False),
                "unavailable_breakdown": avail["unavailable_breakdown"],
                "available_beds": avail["available_beds"],
                "restricted_beds": avail["restricted_beds"],
            })

        # 按暗池评分降序排列
        depts_data.sort(key=lambda x: x["dark_pool_score"], reverse=True)

        return {
            "status": "success",
            "timestamp": datetime.now().isoformat(),
            "total_depts": len(depts_data),
            "departments": depts_data,
        }

    except Exception as e:
        logger.error(f"获取床位状态失败: {e}")
        return {
            "status": "error",
            "message": str(e),
            "timestamp": datetime.now().isoformat(),
            "departments": [],
        }

"""急诊流转建议 API 路由"""
import logging
from datetime import datetime
from typing import Dict, Any, List

from fastapi import APIRouter

from src.adapters.data_loader import DataLoader
from src.engine.availability_engine import AvailabilityEngine
from src.engine.dark_pool_detector import DarkPoolDetector
from src.models import RecommendationItem

logger = logging.getLogger(__name__)

router = APIRouter()

# 暗池评分阈值：超过此值认为科室有「暗池」问题，急诊患者不宜优先收治
DARK_POOL_EXCLUDE_THRESHOLD = 5.0
# 暗池比例阈值：超过此比例认为异常
DARK_POOL_RATIO_EXCLUDE_THRESHOLD = 0.3


def get_data_loader() -> DataLoader:
    """获取数据加载器实例"""
    return DataLoader()


def _compute_recommendations(
    availability_results: List[Dict[str, Any]],
    dark_pool_results: List[Dict[str, Any]],
    exclude_threshold: float = DARK_POOL_EXCLUDE_THRESHOLD,
    ratio_threshold: float = DARK_POOL_RATIO_EXCLUDE_THRESHOLD,
) -> List[Dict[str, Any]]:
    """
    计算急诊流转建议

    规则：
    1. 排除暗池评分超过阈值或 anomaly_flag=True 的科室
    2. 排除名义可用为 0 的科室（无床可住）
    3. 按实际可用床位数降序排列
    4. 实际可用相同的科室，按暗池评分升序（越清澈越好）

    Args:
        availability_results: AvailabilityEngine.compute_all_depts() 的输出
        dark_pool_results: DarkPoolDetector.detect_as_dicts() 的输出
        exclude_threshold: 暗池评分阈值
        ratio_threshold: 暗池比例阈值

    Returns:
        急诊流转建议列表
    """
    # 构建科室 -> 暗池信息的映射
    dark_pool_map = {r["dept"]: r for r in dark_pool_results}

    recommendations: List[Dict[str, Any]] = []
    priority = 1

    for avail in availability_results:
        dept = avail["dept"]
        total = avail["total"]
        nominal_available = avail["nominal_available"]
        actual_available = avail["actual_available"]
        available_beds = avail.get("available_beds", [])
        restricted_beds = avail.get("restricted_beds", [])

        # 跳过无可用床位的科室
        if actual_available <= 0:
            continue

        # 跳过名义可用为 0 的科室（完全被占用或异常）
        if nominal_available <= 0:
            continue

        dark_pool_info = dark_pool_map.get(dept, {})
        dark_pool_score = dark_pool_info.get("dark_pool_score", 0.0)
        anomaly_flag = dark_pool_info.get("anomaly_flag", False)

        # 排除暗池评分超标或异常的科室
        if dark_pool_score > exclude_threshold or anomaly_flag:
            continue

        # 计算推荐原因
        reasons = []
        if dark_pool_score > 2.0:
            reasons.append(f"轻度暗池（评分{dark_pool_score}，尚可接受）")
        if restricted_beds:
            reasons.append(f"部分床位有专科限制（共{len(restricted_beds)}张）")
        if available_beds:
            reasons.append(f"实际可用床位{actual_available}张（床号:{','.join(available_beds[:3])}{'...' if len(available_beds) > 3 else ''}）")

        if not reasons:
            reasons.append("床位充足，无明显限制")

        recommendations.append({
            "dept": dept,
            "actual_available": actual_available,
            "priority": priority,
            "reason": "；".join(reasons),
            "dark_pool_score": dark_pool_score,
            "anomaly_flag": anomaly_flag,
        })

        priority += 1

    # 按实际可用床位数降序排列，同数时按暗池评分升序
    recommendations.sort(key=lambda x: (-x["actual_available"], x["dark_pool_score"]))

    # 重新分配优先级
    for i, rec in enumerate(recommendations):
        rec["priority"] = i + 1

    return recommendations


@router.get("/recommendations")
async def get_recommendations() -> Dict[str, Any]:
    """
    获取急诊流转建议

    根据暗池分析返回急诊患者最优收治科室建议：
    - 排除暗池评分过高或异常的科室
    - 优先推荐实际可用床位多的科室
    - 提供推荐原因说明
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

        # 计算建议
        recommendations = _compute_recommendations(availability_results, dark_pool_results)

        return {
            "status": "success",
            "timestamp": datetime.now().isoformat(),
            "total_recommended": len(recommendations),
            "recommendations": recommendations,
        }

    except Exception as e:
        logger.error(f"获取急诊流转建议失败: {e}")
        return {
            "status": "error",
            "message": str(e),
            "timestamp": datetime.now().isoformat(),
            "total_recommended": 0,
            "recommendations": [],
        }

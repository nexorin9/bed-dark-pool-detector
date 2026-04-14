"""Web看板数据 API 路由 - Task 23"""
import logging
from datetime import datetime
from typing import Dict, Any

from fastapi import APIRouter

from src.adapters.data_loader import DataLoader
from src.engine.availability_engine import AvailabilityEngine
from src.engine.dark_pool_detector import DarkPoolDetector
from src.web.heatmap import HeatmapGenerator
from src.web.gantt import GanttChartGenerator
from src.models import DashboardData, DarkPoolSummary

logger = logging.getLogger(__name__)

router = APIRouter()


def get_data_loader() -> DataLoader:
    """获取数据加载器实例"""
    return DataLoader()


def _compute_severity(
    total_gap_beds: int,
    avg_score: float,
    anomaly_count: int,
    total_depts: int,
) -> str:
    """根据暗池指标计算整体严重程度"""
    if anomaly_count >= 3 or avg_score >= 7.0:
        return "critical"
    elif anomaly_count >= 2 or avg_score >= 5.0:
        return "severe"
    elif avg_score >= 3.0 or total_gap_beds > 10:
        return "moderate"
    elif avg_score >= 1.5 or total_gap_beds > 5:
        return "mild"
    return "normal"


def _build_dashboard_response() -> Dict[str, Any]:
    """
    构建完整的看板数据响应

    Returns:
        包含暗池分析、热力图、甘特图、建议的完整数据
    """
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

    # 计算全局汇总
    total_gap_beds = sum(r.get("gap_beds", 0) for r in dark_pool_results)
    avg_score = sum(r.get("dark_pool_score", 0.0) for r in dark_pool_results) / max(len(dark_pool_results), 1)
    anomaly_count = sum(1 for r in dark_pool_results if r.get("anomaly_flag", False))
    total_depts = len(dark_pool_results)
    severity = _compute_severity(total_gap_beds, avg_score, anomaly_count, total_depts)

    dark_pool_summary = DarkPoolSummary(
        total_gap_beds=total_gap_beds,
        avg_dark_pool_score=round(avg_score, 2),
        anomaly_dept_count=anomaly_count,
        severity=severity,
        total_depts=total_depts,
    )

    # 生成热力图数据（24小时粒度）
    heatmap_gen = HeatmapGenerator(beds, discharges, transfers)
    heatmap_data = heatmap_gen.generate(granularity="hourly", hours_ahead=24)

    # 生成甘特图数据（72小时范围）
    gantt_gen = GanttChartGenerator(beds, discharges, transfers)
    gantt_data = gantt_gen.generate(time_range_hours=72)

    # 生成急诊流转建议
    from src.api.routes.recommendations import _compute_recommendations
    recommendations = _compute_recommendations(availability_results, dark_pool_results)

    return {
        "dark_pool_results": dark_pool_results,
        "dark_pool_summary": dark_pool_summary.model_dump(),
        "dept_availability": availability_results,
        "recommendations": recommendations,
        "heatmap_data": heatmap_data,
        "gantt_data": gantt_data,
    }


@router.get("/dashboard")
async def get_dashboard() -> Dict[str, Any]:
    """
    获取Web看板数据

    一次性返回暗池分析 + 热力图数据 + 甘特图数据，供 Web 看板调用。
    该端点为看板的单一数据入口，避免前端多次请求。

    Returns:
        包含以下内容的完整看板数据：
        - dark_pool_results: 各科室暗池检测结果
        - dark_pool_summary: 全院暗池汇总
        - dept_availability: 科室床位可用性
        - recommendations: 急诊流转建议
        - heatmap_data: 热力图数据
        - gantt_data: 甘特图数据
    """
    try:
        data = _build_dashboard_response()

        return {
            "status": "success",
            "timestamp": datetime.now().isoformat(),
            "data": data,
        }

    except Exception as e:
        logger.error(f"获取看板数据失败: {e}")
        return {
            "status": "error",
            "message": str(e),
            "timestamp": datetime.now().isoformat(),
            "data": {
                "dark_pool_results": [],
                "dark_pool_summary": {
                    "total_gap_beds": 0,
                    "avg_dark_pool_score": 0.0,
                    "anomaly_dept_count": 0,
                    "severity": "unknown",
                    "total_depts": 0,
                },
                "dept_availability": [],
                "recommendations": [],
                "heatmap_data": {},
                "gantt_data": {},
            },
        }


@router.get("/dashboard/summary")
async def get_dashboard_summary() -> Dict[str, Any]:
    """
    获取看板摘要数据（轻量级）

    仅返回关键指标，用于快速刷新显示。
    """
    try:
        data = _build_dashboard_response()

        summary = data["dark_pool_summary"]
        recommendations = data["recommendations"]

        return {
            "status": "success",
            "timestamp": datetime.now().isoformat(),
            "summary": {
                "total_gap_beds": summary["total_gap_beds"],
                "avg_dark_pool_score": summary["avg_dark_pool_score"],
                "anomaly_dept_count": summary["anomaly_dept_count"],
                "severity": summary["severity"],
                "total_depts": summary["total_depts"],
                "recommended_count": len(recommendations),
                "top_recommendation": recommendations[0] if recommendations else None,
            },
        }

    except Exception as e:
        logger.error(f"获取看板摘要失败: {e}")
        return {
            "status": "error",
            "message": str(e),
            "timestamp": datetime.now().isoformat(),
            "summary": None,
        }

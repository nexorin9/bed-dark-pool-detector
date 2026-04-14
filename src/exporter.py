"""数据导出模块"""
import csv
import json
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional


def export_to_csv(
    dark_pool_results: List[Dict[str, Any]],
    output_path: str = "dark_pool_export.csv",
    include_timestamp: bool = True,
) -> str:
    """
    将暗池检测结果导出为 CSV 文件

    Args:
        dark_pool_results: 暗池检测结果列表（字典格式）
        output_path: 输出文件路径
        include_timestamp: 是否包含导出时间戳

    Returns:
        输出文件路径
    """
    if not dark_pool_results:
        # 创建空文件
        with open(output_path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow([
                "科室", "总床位", "名义可用", "实际可用",
                "暗池床位", "暗池评分", "异常标记",
                "占用", "已预约", "转科中", "感染隔离", "专科限制", "已出院待更新",
                "可用床位", "有限制床位"
            ])
        return output_path

    timestamp = datetime.now().isoformat() if include_timestamp else None

    headers = [
        "科室", "总床位", "名义可用", "实际可用",
        "暗池床位", "暗池评分", "异常标记",
        "占用", "已预约", "转科中", "感染隔离", "专科限制", "已出院待更新",
        "可用床位", "有限制床位"
    ]
    if timestamp:
        headers.append("导出时间")

    with open(output_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(headers)

        for result in dark_pool_results:
            breakdown = result.get("unavailable_breakdown", {})
            available_beds = ";".join(result.get("available_beds", []))
            restricted_beds = ";".join(result.get("restricted_beds", []))

            row = [
                result.get("dept", ""),
                result.get("total", 0),
                result.get("nominal_available", 0),
                result.get("actual_available", 0),
                result.get("gap_beds", 0),
                result.get("dark_pool_score", 0.0),
                "是" if result.get("anomaly_flag") else "否",
                breakdown.get("occupied", 0),
                breakdown.get("reserved", 0),
                breakdown.get("transferring", 0),
                breakdown.get("infection_isolation", 0),
                breakdown.get("specialty_restricted", 0),
                breakdown.get("discharged_pending", 0),
                available_beds,
                restricted_beds,
            ]
            if timestamp:
                row.append(timestamp)
            writer.writerow(row)

    return output_path


def export_to_json(
    dark_pool_results: List[Dict[str, Any]],
    summary: Optional[Dict[str, Any]] = None,
    output_path: str = "dark_pool_export.json",
) -> str:
    """
    将暗池检测结果导出为 JSON 文件

    Args:
        dark_pool_results: 暗池检测结果列表
        summary: 全局汇总信息
        output_path: 输出文件路径

    Returns:
        输出文件路径
    """
    export_data = {
        "export_time": datetime.now().isoformat(),
        "results": dark_pool_results,
    }

    if summary:
        export_data["summary"] = summary

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(export_data, f, ensure_ascii=False, indent=2)

    return output_path


def export_recommendations_to_csv(
    recommendations: List[Dict[str, Any]],
    output_path: str = "recommendations_export.csv",
) -> str:
    """
    将急诊流转建议导出为 CSV 文件

    Args:
        recommendations: 建议列表
        output_path: 输出文件路径

    Returns:
        输出文件路径
    """
    with open(output_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["科室", "实际可用床位", "优先级", "推荐原因"])

        for rec in recommendations:
            writer.writerow([
                rec.get("dept", ""),
                rec.get("actual_available", 0),
                rec.get("priority", 0),
                rec.get("reason", ""),
            ])

    return output_path


def export_dept_availability_to_csv(
    dept_availability: List[Dict[str, Any]],
    output_path: str = "dept_availability_export.csv",
) -> str:
    """
    将科室可用性详情导出为 CSV 文件

    Args:
        dept_availability: 科室可用性列表
        output_path: 输出文件路径

    Returns:
        输出文件路径
    """
    with open(output_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow([
            "科室", "总床位", "名义可用", "实际可用",
            "占用", "已预约", "转科中", "感染隔离", "专科限制", "已出院待更新",
            "可用床位号", "有限制床位号"
        ])

        for dept in dept_availability:
            breakdown = dept.get("unavailable_breakdown", {})
            if isinstance(breakdown, dict):
                occ = breakdown.get("occupied", 0)
                res = breakdown.get("reserved", 0)
                trans = breakdown.get("transferring", 0)
                inf = breakdown.get("infection_isolation", 0)
                spec = breakdown.get("specialty_restricted", 0)
                disc = breakdown.get("discharged_pending", 0)
            else:
                occ = res = trans = inf = spec = disc = 0

            writer.writerow([
                dept.get("dept", ""),
                dept.get("total", 0),
                dept.get("nominal_available", 0),
                dept.get("actual_available", 0),
                occ, res, trans, inf, spec, disc,
                ";".join(dept.get("available_beds", [])),
                ";".join(dept.get("restricted_beds", [])),
            ])

    return output_path


class Exporter:
    """导出器封装类"""

    def __init__(self, output_dir: str = "."):
        """
        初始化导出器

        Args:
            output_dir: 输出目录路径
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def export_dark_pool(
        self,
        dark_pool_results: List[Dict[str, Any]],
        summary: Optional[Dict[str, Any]] = None,
        prefix: str = "dark_pool",
    ) -> Dict[str, str]:
        """
        导出暗池数据（CSV + JSON）

        Args:
            dark_pool_results: 暗池检测结果
            summary: 全局汇总
            prefix: 文件名前缀

        Returns:
            导出文件路径字典
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        csv_path = self.output_dir / f"{prefix}_{timestamp}.csv"
        json_path = self.output_dir / f"{prefix}_{timestamp}.json"

        export_to_csv(dark_pool_results, str(csv_path))
        export_to_json(dark_pool_results, summary, str(json_path))

        return {
            "csv": str(csv_path),
            "json": str(json_path),
        }

    def export_recommendations(
        self,
        recommendations: List[Dict[str, Any]],
        prefix: str = "recommendations",
    ) -> str:
        """
        导出急诊流转建议

        Args:
            recommendations: 建议列表
            prefix: 文件名前缀

        Returns:
            输出文件路径
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        csv_path = self.output_dir / f"{prefix}_{timestamp}.csv"
        return export_recommendations_to_csv(recommendations, str(csv_path))
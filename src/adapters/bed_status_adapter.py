"""床位状态适配器"""
import csv
import os
from typing import List, Dict, Any
from datetime import datetime
from .base import BaseAdapter


class BedStatusAdapter(BaseAdapter):
    """床位状态适配器，从 beds.csv 读取床位数据"""

    def fetch_all(self) -> List[Dict[str, Any]]:
        """
        获取所有床位状态记录

        Returns:
            床位状态列表
        """
        records = []
        if not os.path.exists(self.data_source):
            return records

        with open(self.data_source, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                record = self._parse_row(row)
                records.append(record)
        return records

    def fetch_by_dept(self, dept_name: str) -> List[Dict[str, Any]]:
        """
        按科室获取床位状态

        Args:
            dept_name: 科室名称

        Returns:
            该科室的床位列表
        """
        all_records = self.fetch_all()
        return [r for r in all_records if r.get("dept") == dept_name]

    def _safe_get(self, row: Dict[str, str], key: str) -> str | None:
        """安全获取CSV字段"""
        val = row.get(key)
        if val is None:
            return None
        val = val.strip()
        return val if val else None

    def _parse_row(self, row: Dict[str, str]) -> Dict[str, Any]:
        """
        解析CSV行为标准记录格式

        Args:
            row: CSV原始行

        Returns:
            解析后的记录字典
        """
        return {
            "dept": self._safe_get(row, "dept") or "",
            "bed_no": self._safe_get(row, "bed_no") or "",
            "status": self._safe_get(row, "status") or "",
            "check_in_date": self._safe_get(row, "check_in_date"),
            "patient_id": self._safe_get(row, "patient_id"),
            "special_flags": self._safe_get(row, "special_flags"),
        }

    def get_dept_summary(self) -> Dict[str, Dict[str, Any]]:
        """
        获取各科室床位汇总

        Returns:
            科室汇总信息，包含总床位数、各状态数量
        """
        all_records = self.fetch_all()
        summary = {}

        for record in all_records:
            dept = record["dept"]
            if dept not in summary:
                summary[dept] = {
                    "total": 0,
                    "occupied": 0,
                    "available": 0,
                    "reserved": 0,
                    "transferring": 0,
                }

            summary[dept]["total"] += 1
            status = record["status"]
            if status in summary[dept]:
                summary[dept][status] += 1

        return summary

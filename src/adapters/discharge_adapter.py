"""出院记录适配器"""
import csv
import os
from typing import List, Dict, Any
from datetime import datetime
from .base import BaseAdapter


class DischargeAdapter(BaseAdapter):
    """出院记录适配器，从 discharges.csv 读取出院数据"""

    def fetch_all(self) -> List[Dict[str, Any]]:
        """
        获取所有出院记录

        Returns:
            出院记录列表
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
        按科室获取出院记录

        Args:
            dept_name: 科室名称

        Returns:
            该科室的出院记录列表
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
        discharge_time = self._safe_get(row, "discharge_time")
        expected_discharge_time = self._safe_get(row, "expected_discharge_time")

        return {
            "patient_id": self._safe_get(row, "patient_id") or "",
            "dept": self._safe_get(row, "dept") or "",
            "discharge_time": discharge_time,
            "expected_discharge_time": expected_discharge_time,
            "discharge_type": self._safe_get(row, "discharge_type") or "",
            "notes": self._safe_get(row, "notes"),
        }

    def get_upcoming_discharges(self, within_hours: int = 24) -> List[Dict[str, Any]]:
        """
        获取即将出院的记录（当前时间之后指定小时内）

        Args:
            within_hours: 时间范围（小时）

        Returns:
            即将出院的记录列表
        """
        all_records = self.fetch_all()
        now = datetime.now()
        upcoming = []

        for record in all_records:
            discharge_time_str = record.get("discharge_time")
            if not discharge_time_str:
                continue
            try:
                discharge_time = datetime.strptime(discharge_time_str, "%Y-%m-%d %H:%M:%S")
                if 0 <= (discharge_time - now).total_seconds() <= within_hours * 3600:
                    upcoming.append(record)
            except ValueError:
                continue

        return upcoming

    def get_dept_discharge_count(self) -> Dict[str, int]:
        """
        获取各科室出院记录数量

        Returns:
            科室 -> 出院数量的字典
        """
        all_records = self.fetch_all()
        counts: Dict[str, int] = {}
        for record in all_records:
            dept = record.get("dept")
            if dept:
                counts[dept] = counts.get(dept, 0) + 1
        return counts

"""转科记录适配器"""
import csv
import os
from typing import List, Dict, Any
from datetime import datetime
from .base import BaseAdapter


class TransferAdapter(BaseAdapter):
    """转科记录适配器，从 transfers.csv 读取转科数据"""

    def fetch_all(self) -> List[Dict[str, Any]]:
        """
        获取所有转科记录

        Returns:
            转科记录列表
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
        按源科室或目标科室获取转科记录

        Args:
            dept_name: 科室名称

        Returns:
            该科室相关的转科记录列表（作为源科室或目标科室）
        """
        all_records = self.fetch_all()
        return [
            r for r in all_records
            if r.get("source_dept") == dept_name or r.get("target_dept") == dept_name
        ]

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
            "patient_id": self._safe_get(row, "patient_id") or "",
            "source_dept": self._safe_get(row, "source_dept") or "",
            "target_dept": self._safe_get(row, "target_dept") or "",
            "transfer_time": self._safe_get(row, "transfer_time"),
            "transfer_reason": self._safe_get(row, "transfer_reason"),
            "status": self._safe_get(row, "status") or "",
        }

    def get_pending_transfers(self) -> List[Dict[str, Any]]:
        """
        获取待完成的转科记录（status=pending）

        Returns:
            待完成转科记录列表
        """
        all_records = self.fetch_all()
        return [r for r in all_records if r.get("status") == "pending"]

    def get_dept_transfer_out_count(self) -> Dict[str, int]:
        """
        获取各科室转出数量

        Returns:
            科室 -> 转出数量的字典
        """
        all_records = self.fetch_all()
        counts: Dict[str, int] = {}
        for record in all_records:
            source_dept = record.get("source_dept")
            if source_dept:
                counts[source_dept] = counts.get(source_dept, 0) + 1
        return counts

    def get_dept_transfer_in_count(self) -> Dict[str, int]:
        """
        获取各科室转入数量

        Returns:
            科室 -> 转入数量的字典
        """
        all_records = self.fetch_all()
        counts: Dict[str, int] = {}
        for record in all_records:
            target_dept = record.get("target_dept")
            if target_dept:
                counts[target_dept] = counts.get(target_dept, 0) + 1
        return counts

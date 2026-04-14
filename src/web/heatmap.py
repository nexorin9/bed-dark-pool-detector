"""热力图可视化模块 - 科室×时段床位可用性热力图数据生成"""
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta


class HeatmapGenerator:
    """
    热力图数据生成器

    生成科室×时段床位可用性热力图数据（JSON格式，含科室名、时段、可用率、颜色标记）。

    热力图展示内容：
    - X轴：时段（可配置粒度：小时/班次/天）
    - Y轴：科室
    - 颜色：可用率（绿=高，红=低）
    """

    # 可用率颜色阈值
    COLOR_THRESHOLDS = {
        "high": 0.7,      # 绿色：可用率 >= 70%
        "medium": 0.4,   # 黄色：可用率 40%-70%
        "low": 0.2,      # 橙色：可用率 20%-40%
        "critical": 0.0, # 红色：可用率 < 20%
    }

    # 班次定义（小时）
    SHIFT_HOURS = {
        "夜班": (0, 8),
        "白班": (8, 16),
        "晚班": (16, 24),
    }

    def __init__(
        self,
        beds: List[Dict[str, Any]],
        discharges: List[Dict[str, Any]],
        transfers: List[Dict[str, Any]],
        reference_time: Optional[datetime] = None,
    ):
        """
        初始化热力图生成器

        Args:
            beds: 床位状态列表
            discharges: 出院记录列表
            transfers: 转科记录列表
            reference_time: 参考时间
        """
        self.beds = beds
        self.discharges = discharges
        self.transfers = transfers
        self.reference_time = reference_time or datetime.now()

        # 建立科室 -> 床位列表索引
        self._dept_beds_index: Dict[str, List[Dict[str, Any]]] = {}
        for bed in beds:
            dept = bed.get("dept", "")
            if dept:
                self._dept_beds_index.setdefault(dept, []).append(bed)

        # 预处理已出院患者ID集合
        self._discharged_patient_ids: set = set()
        for record in discharges:
            discharge_time_str = record.get("discharge_time")
            if not discharge_time_str:
                continue
            try:
                discharge_time = datetime.strptime(discharge_time_str, "%Y-%m-%d %H:%M:%S")
                if discharge_time <= self.reference_time:
                    self._discharged_patient_ids.add(record.get("patient_id"))
            except ValueError:
                continue

        # 预处理转科中患者ID集合
        self._transferring_patient_ids: set = set()
        for record in transfers:
            if record.get("status") == "pending":
                self._transferring_patient_ids.add(record.get("patient_id"))

    def _parse_datetime(self, dt_str: Optional[str]) -> Optional[datetime]:
        """解析日期时间字符串"""
        if not dt_str:
            return None
        try:
            return datetime.strptime(dt_str, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            try:
                return datetime.strptime(dt_str, "%Y-%m-%d")
            except ValueError:
                return None

    def _is_bed_available(
        self,
        bed: Dict[str, Any],
    ) -> bool:
        """判断床位是否实际可用"""
        status = bed.get("status", "")
        if status != "available":
            return False

        patient_id = bed.get("patient_id")
        if patient_id and patient_id in self._discharged_patient_ids:
            return True
        if patient_id and patient_id in self._transferring_patient_ids:
            return False

        special_flags = bed.get("special_flags", "") or ""
        flags_lower = [f.strip().lower() for f in special_flags.split(",")]
        if any(f in {"infected", "isolation", "感染", "隔离"} for f in flags_lower):
            return False

        return True

    def _get_dept_availability_now(self, dept_name: str) -> float:
        """获取科室当前可用率"""
        dept_beds = self._dept_beds_index.get(dept_name, [])
        if not dept_beds:
            return 0.0

        total = len(dept_beds)
        available_count = sum(1 for bed in dept_beds if self._is_bed_available(bed))
        return available_count / total if total > 0 else 0.0

    def _estimate_availability_at_hour(
        self,
        dept_name: str,
        hour_offset: int,
    ) -> float:
        """
        估算某小时后的可用率

        基于当前床位状态和出院计划推算
        """
        dept_beds = self._dept_beds_index.get(dept_name, [])
        if not dept_beds:
            return 0.0

        total = len(dept_beds)
        future_time = self.reference_time + timedelta(hours=hour_offset)

        available_count = 0
        for bed in dept_beds:
            status = bed.get("status", "")

            if status == "available":
                # 检查是否有隔离标志
                special_flags = bed.get("special_flags", "") or ""
                flags_lower = [f.strip().lower() for f in special_flags.split(",")]
                if any(f in {"infected", "isolation", "感染", "隔离"} for f in flags_lower):
                    continue
                available_count += 1

            elif status == "occupied":
                patient_id = bed.get("patient_id", "")
                # 检查是否已出院
                if patient_id in self._discharged_patient_ids:
                    available_count += 1
                    continue

                # 检查预计出院时间
                for record in self.discharges:
                    if record.get("patient_id") == patient_id:
                        expected_str = record.get("expected_discharge_time")
                        expected = self._parse_datetime(expected_str)
                        if expected and expected <= future_time:
                            available_count += 1
                        break

            elif status == "reserved":
                # 预约床位，检查预约时间
                check_in_str = bed.get("check_in_date")
                check_in = self._parse_datetime(check_in_str)
                if check_in and check_in > future_time:
                    available_count += 1

        return available_count / total if total > 0 else 0.0

    def _get_color_for_rate(self, rate: float) -> str:
        """根据可用率返回颜色标记"""
        if rate >= self.COLOR_THRESHOLDS["high"]:
            return "green"
        elif rate >= self.COLOR_THRESHOLDS["medium"]:
            return "yellow"
        elif rate >= self.COLOR_THRESHOLDS["low"]:
            return "orange"
        else:
            return "red"

    def generate_hourly(
        self,
        hours_ahead: int = 24,
    ) -> Dict[str, Any]:
        """
        生成按小时粒度的热力图数据

        Args:
            hours_ahead: 向前预测的小时数

        Returns:
            热力图数据字典
        """
        departments = sorted(self._dept_beds_index.keys())
        time_slots = []

        for h in range(hours_ahead + 1):
            future_time = self.reference_time + timedelta(hours=h)
            time_slots.append({
                "hour_offset": h,
                "label": future_time.strftime("%m-%d %H:00"),
                "datetime": future_time.isoformat(),
            })

        cells = []
        for dept in departments:
            for slot in time_slots:
                rate = self._estimate_availability_at_hour(dept, slot["hour_offset"])
                cells.append({
                    "dept": dept,
                    "hour_offset": slot["hour_offset"],
                    "label": slot["label"],
                    "availability_rate": round(rate, 3),
                    "color": self._get_color_for_rate(rate),
                })

        return {
            "type": "hourly",
            "departments": departments,
            "time_slots": time_slots,
            "cells": cells,
            "reference_time": self.reference_time.isoformat(),
            "generated_at": datetime.now().isoformat(),
        }

    def generate_shift_based(
        self,
        days_ahead: int = 7,
    ) -> Dict[str, Any]:
        """
        生成按班次粒度的热力图数据

        Args:
            days_ahead: 向前预测的天数

        Returns:
            热力图数据字典
        """
        departments = sorted(self._dept_beds_index.keys())
        time_slots = []

        for day in range(days_ahead + 1):
            for shift_name, (start_hour, end_hour) in self.SHIFT_HOURS.items():
                future_date = self.reference_time.date() + timedelta(days=day)
                time_slots.append({
                    "day_offset": day,
                    "shift": shift_name,
                    "start_hour": start_hour,
                    "label": f"D{day+1} {shift_name}",
                    "datetime": datetime.combine(future_date, datetime.min.time()).replace(hour=start_hour).isoformat(),
                })

        cells = []
        for dept in departments:
            for i, slot in enumerate(time_slots):
                # 估算该班次平均可用率（使用班次中间点）
                mid_hour = slot["start_hour"] + 4
                rate = self._estimate_availability_at_hour(dept, slot["day_offset"] * 24 + mid_hour)
                cells.append({
                    "dept": dept,
                    "time_slot_index": i,
                    "label": slot["label"],
                    "availability_rate": round(rate, 3),
                    "color": self._get_color_for_rate(rate),
                })

        return {
            "type": "shift_based",
            "departments": departments,
            "time_slots": time_slots,
            "cells": cells,
            "reference_time": self.reference_time.isoformat(),
            "generated_at": datetime.now().isoformat(),
        }

    def generate_daily(
        self,
        days_ahead: int = 7,
    ) -> Dict[str, Any]:
        """
        生成按天粒度的热力图数据

        Args:
            days_ahead: 向前预测的天数

        Returns:
            热力图数据字典
        """
        departments = sorted(self._dept_beds_index.keys())
        time_slots = []

        for day in range(days_ahead + 1):
            future_date = self.reference_time.date() + timedelta(days=day)
            time_slots.append({
                "day_offset": day,
                "label": future_date.strftime("%m-%d"),
                "datetime": datetime.combine(future_date, datetime.min.time()).isoformat(),
            })

        cells = []
        for dept in departments:
            for slot in time_slots:
                # 估算当天平均可用率（使用中午12点）
                rate = self._estimate_availability_at_hour(dept, slot["day_offset"] * 24 + 12)
                cells.append({
                    "dept": dept,
                    "day_offset": slot["day_offset"],
                    "label": slot["label"],
                    "availability_rate": round(rate, 3),
                    "color": self._get_color_for_rate(rate),
                })

        return {
            "type": "daily",
            "departments": departments,
            "time_slots": time_slots,
            "cells": cells,
            "reference_time": self.reference_time.isoformat(),
            "generated_at": datetime.now().isoformat(),
        }

    def generate(
        self,
        granularity: str = "hourly",
        **kwargs,
    ) -> Dict[str, Any]:
        """
        生成热力图数据（统一入口）

        Args:
            granularity: 粒度类型 ("hourly", "shift_based", "daily")

        Returns:
            热力图数据字典
        """
        if granularity == "shift_based":
            return self.generate_shift_based(**kwargs)
        elif granularity == "daily":
            return self.generate_daily(**kwargs)
        else:
            return self.generate_hourly(**kwargs)

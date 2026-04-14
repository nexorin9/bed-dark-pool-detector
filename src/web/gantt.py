"""甘特图可视化模块 - 急诊患者等待时长甘特图数据生成"""
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta


class GanttChartGenerator:
    """
    甘特图数据生成器

    根据当前床位状态和出院计划，生成急诊患者等待时长的甘特图数据（JSON格式，供前端渲染）。

    甘特图展示内容：
    - 各科室床位占用时间线
    - 急诊患者等待时长（从等待到收治）
    - 预计出院时间点（帮助预测腾空床位）
    - 转科流程时间线
    """

    def __init__(
        self,
        beds: List[Dict[str, Any]],
        discharges: List[Dict[str, Any]],
        transfers: List[Dict[str, Any]],
        reference_time: Optional[datetime] = None,
    ):
        """
        初始化甘特图生成器

        Args:
            beds: 床位状态列表
            discharges: 出院记录列表
            transfers: 转科记录列表
            reference_time: 参考时间，默认为当前时间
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

        # 建立患者ID -> 出院记录索引
        self._patient_discharge_index: Dict[str, Dict[str, Any]] = {}
        for record in discharges:
            patient_id = record.get("patient_id")
            if patient_id:
                self._patient_discharge_index[patient_id] = record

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

    def _get_bed_occupancy_timeline(
        self,
        bed: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        """
        获取单个床位的占用时间线

        Returns:
            时间线事件列表，每个事件包含：start, end, type, patient_id, label
        """
        events = []
        bed_no = bed.get("bed_no", "")
        dept = bed.get("dept", "")
        status = bed.get("status", "")
        patient_id = bed.get("patient_id")
        check_in_date_str = bed.get("check_in_date")
        special_flags = bed.get("special_flags", "") or ""

        check_in_date = self._parse_datetime(check_in_date_str)
        check_in = check_in_date or self.reference_time

        if status == "occupied" and patient_id:
            # 查找出院时间
            discharge_record = self._patient_discharge_index.get(patient_id, {})
            expected_discharge = self._parse_datetime(
                discharge_record.get("expected_discharge_time")
            )
            actual_discharge = self._parse_datetime(
                discharge_record.get("discharge_time")
            )

            end_time = actual_discharge or expected_discharge or (
                self.reference_time + timedelta(hours=24)
            )

            # 判断是否有特殊标志
            flags_lower = [f.strip().lower() for f in special_flags.split(",") if f.strip()]
            flag_labels = []
            if any(f in {"infected", "isolation", "感染", "隔离"} for f in flags_lower):
                flag_labels.append("感染")
            if any(f in {"专科限制"} for f in flags_lower):
                flag_labels.append("专科限制")

            label_suffix = f" ({','.join(flag_labels)})" if flag_labels else ""

            events.append({
                "bed_no": bed_no,
                "dept": dept,
                "start": check_in.isoformat(),
                "end": end_time.isoformat(),
                "type": "occupied",
                "patient_id": patient_id,
                "label": f"患者 {patient_id}{label_suffix}",
            })

            # 如果有预计出院时间，添加预计出院标记
            if expected_discharge and expected_discharge > self.reference_time:
                events.append({
                    "bed_no": bed_no,
                    "dept": dept,
                    "start": expected_discharge.isoformat(),
                    "end": expected_discharge.isoformat(),
                    "type": "expected_discharge",
                    "patient_id": patient_id,
                    "label": f"预计出院 {patient_id}",
                })

        elif status == "reserved" and patient_id:
            # 预约床位
            events.append({
                "bed_no": bed_no,
                "dept": dept,
                "start": check_in.isoformat(),
                "end": (check_in + timedelta(hours=24)).isoformat(),
                "type": "reserved",
                "patient_id": patient_id,
                "label": f"预约 {patient_id}",
            })

        elif status == "transferring":
            # 转科中
            events.append({
                "bed_no": bed_no,
                "dept": dept,
                "start": check_in.isoformat(),
                "end": (check_in + timedelta(hours=4)).isoformat(),
                "type": "transferring",
                "patient_id": patient_id,
                "label": f"转科中 {patient_id or ''}",
            })

        elif status == "available":
            # 可用床位
            events.append({
                "bed_no": bed_no,
                "dept": dept,
                "start": self.reference_time.isoformat(),
                "end": (self.reference_time + timedelta(hours=2)).isoformat(),
                "type": "available",
                "patient_id": None,
                "label": "可用",
            })

        return events

    def _get_waiting_patients_timeline(
        self,
    ) -> List[Dict[str, Any]]:
        """
        获取急诊等待患者的甘特图数据

        模拟急诊患者等待时长可视化
        """
        waiting_events = []

        # 查找状态为 available 但有特殊限制的床位（潜在可等待床位）
        for dept_name, dept_beds in self._dept_beds_index.items():
            for bed in dept_beds:
                special_flags = bed.get("special_flags", "") or ""
                flags_lower = [f.strip().lower() for f in special_flags.split(",") if f.strip()]

                # 感染/隔离床位：显示为等待区域
                if any(f in {"infected", "isolation", "感染", "隔离"} for f in flags_lower):
                    # 显示预计解除隔离时间（假设 48 小时后）
                    bed_no = bed.get("bed_no", "")
                    patient_id = bed.get("patient_id") or "待定"

                    # 查找该患者的入院时间和预计出院
                    check_in_str = bed.get("check_in_date")
                    check_in = self._parse_datetime(check_in_str) or self.reference_time

                    waiting_events.append({
                        "bed_no": bed_no,
                        "dept": dept_name,
                        "start": check_in.isoformat(),
                        "end": (check_in + timedelta(hours=48)).isoformat(),
                        "type": "waiting",
                        "patient_id": patient_id,
                        "label": f"感染隔离中 {patient_id}",
                    })

        return waiting_events

    def _get_transfer_timeline(
        self,
    ) -> List[Dict[str, Any]]:
        """获取转科流程时间线"""
        transfer_events = []

        for record in self.transfers:
            patient_id = record.get("patient_id", "")
            source_dept = record.get("source_dept", "")
            target_dept = record.get("target_dept", "")
            transfer_time_str = record.get("transfer_time")
            status = record.get("status", "")

            transfer_time = self._parse_datetime(transfer_time_str) or self.reference_time

            if status == "pending":
                # 转科进行中
                transfer_events.append({
                    "bed_no": "",
                    "dept": source_dept,
                    "start": transfer_time.isoformat(),
                    "end": (transfer_time + timedelta(hours=2)).isoformat(),
                    "type": "transfer_out",
                    "patient_id": patient_id,
                    "label": f"转出至 {target_dept}",
                })
                transfer_events.append({
                    "bed_no": "",
                    "dept": target_dept,
                    "start": (transfer_time + timedelta(hours=2)).isoformat(),
                    "end": (transfer_time + timedelta(hours=4)).isoformat(),
                    "type": "transfer_in",
                    "patient_id": patient_id,
                    "label": f"从 {source_dept} 转入",
                })
            elif status == "completed":
                # 已完成转科
                transfer_events.append({
                    "bed_no": "",
                    "dept": target_dept,
                    "start": transfer_time.isoformat(),
                    "end": (transfer_time + timedelta(hours=1)).isoformat(),
                    "type": "transfer_completed",
                    "patient_id": patient_id,
                    "label": f"已完成转入 {source_dept}",
                })

        return transfer_events

    def generate(
        self,
        time_range_hours: int = 72,
    ) -> Dict[str, Any]:
        """
        生成甘特图数据

        Args:
            time_range_hours: 时间范围（小时），默认 72 小时（3天）

        Returns:
            甘特图数据字典，包含：
            - events: 时间线事件列表
            - time_range: 时间范围信息
            - departments: 涉及的科室列表
        """
        all_events = []
        departments = set()

        # 遍历所有床位生成占用时间线
        for bed in self.beds:
            dept = bed.get("dept", "")
            if dept:
                departments.add(dept)
            events = self._get_bed_occupancy_timeline(bed)
            all_events.extend(events)

        # 添加等待患者时间线
        waiting_events = self._get_waiting_patients_timeline()
        all_events.extend(waiting_events)

        # 添加转科流程时间线
        transfer_events = self._get_transfer_timeline()
        all_events.extend(transfer_events)

        # 计算时间范围
        start_time = self.reference_time
        end_time = self.reference_time + timedelta(hours=time_range_hours)

        return {
            "events": all_events,
            "time_range": {
                "start": start_time.isoformat(),
                "end": end_time.isoformat(),
                "hours": time_range_hours,
            },
            "departments": sorted(list(departments)),
            "reference_time": self.reference_time.isoformat(),
            "generated_at": datetime.now().isoformat(),
        }

    def generate_by_dept(
        self,
        dept_name: str,
        time_range_hours: int = 72,
    ) -> Dict[str, Any]:
        """
        生成指定科室的甘特图数据

        Args:
            dept_name: 科室名称
            time_range_hours: 时间范围（小时）

        Returns:
            该科室的甘特图数据
        """
        dept_beds = self._dept_beds_index.get(dept_name, [])
        all_events = []

        for bed in dept_beds:
            events = self._get_bed_occupancy_timeline(bed)
            all_events.extend(events)

        # 添加转科相关事件
        for record in self.transfers:
            if record.get("source_dept") == dept_name or record.get("target_dept") == dept_name:
                patient_id = record.get("patient_id", "")
                transfer_time_str = record.get("transfer_time")
                transfer_time = self._parse_datetime(transfer_time_str) or self.reference_time
                status = record.get("status", "")

                if status == "pending":
                    all_events.append({
                        "bed_no": "",
                        "dept": dept_name,
                        "start": transfer_time.isoformat(),
                        "end": (transfer_time + timedelta(hours=2)).isoformat(),
                        "type": "transfer",
                        "patient_id": patient_id,
                        "label": "转科中",
                    })

        start_time = self.reference_time
        end_time = self.reference_time + timedelta(hours=time_range_hours)

        return {
            "dept": dept_name,
            "events": all_events,
            "time_range": {
                "start": start_time.isoformat(),
                "end": end_time.isoformat(),
                "hours": time_range_hours,
            },
            "reference_time": self.reference_time.isoformat(),
        }

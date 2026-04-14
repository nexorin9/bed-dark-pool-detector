"""床位可用性判断引擎"""
from typing import Dict, List, Any, Optional
from datetime import datetime


class AvailabilityEngine:
    """
    床位可用性判断引擎

    计算「实际可用床位」—— 考虑约束条件后的真实可用数量。
    约束条件包括：
    - 已预约（reserved）：已预留给特定患者
    - 专科限制：因专科属性无法接收急诊患者
    - 感染/隔离：因感染控制原因不可用
    - 转科中（transferring）：正在转出中，临时不可用
    - 已出院：患者已出院，床位待消毒
    """

    # 不可用的床位状态
    UNAVAILABLE_STATUSES = {"occupied", "reserved", "transferring"}

    # 特殊标志中表示约束的关键词（专科限制类）
    SPECIALTY_RESTRICTION_FLAGS = {"专科限制"}

    # 感染/隔离相关标志
    INFECTION_FLAGS = {"infected", "isolation", "感染", "隔离"}

    def __init__(
        self,
        beds: List[Dict[str, Any]],
        discharges: List[Dict[str, Any]],
        transfers: List[Dict[str, Any]],
        reference_time: Optional[datetime] = None,
    ):
        """
        初始化可用性引擎

        Args:
            beds: 床位状态列表
            discharges: 出院记录列表
            transfers: 转科记录列表
            reference_time: 参考时间，默认为当前时间；用于测试或历史重算
        """
        self.beds = beds
        self.discharges = discharges
        self.transfers = transfers
        self.reference_time = reference_time or datetime.now()

        # 预处理：建立科室 -> 床位列表的索引
        self._dept_beds_index: Dict[str, List[Dict[str, Any]]] = {}
        for bed in beds:
            dept = bed.get("dept", "")
            if dept:
                self._dept_beds_index.setdefault(dept, []).append(bed)

        # 预处理：已出院患者ID集合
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

        # 预处理：转科中（pending）的患者ID集合
        self._transferring_patient_ids: set = set()
        for record in transfers:
            if record.get("status") == "pending":
                self._transferring_patient_ids.add(record.get("patient_id"))

    def _is_bed_available(
        self,
        bed: Dict[str, Any],
        consider_special_flags: bool = True,
        consider_transferring: bool = True,
    ) -> bool:
        """
        判断单个床位是否实际可用

        Args:
            bed: 床位记录
            consider_special_flags: 是否考虑特殊标志约束
            consider_transferring: 是否考虑转科状态

        Returns:
            True if bed is actually available, False otherwise
        """
        status = bed.get("status", "")

        # 状态为 available 的床位才是候选
        if status != "available":
            return False

        # 如果该床位患者已出院（但状态尚未更新），视为可用
        patient_id = bed.get("patient_id")
        if patient_id and patient_id in self._discharged_patient_ids:
            return True

        # 转科中（pending）的床位不可用
        if consider_transferring and patient_id and patient_id in self._transferring_patient_ids:
            return False

        if not consider_special_flags:
            return True

        # 检查特殊标志约束
        special_flags = bed.get("special_flags", "") or ""
        if not special_flags:
            return True

        flags_lower = [f.strip().lower() for f in special_flags.split(",")]

        # 感染/隔离标志 → 不可用
        for flag in flags_lower:
            if flag in self.INFECTION_FLAGS:
                return False

        return True

    def _is_bed_restricted(
        self,
        bed: Dict[str, Any],
        patient_type: str = "emergency",
    ) -> bool:
        """
        判断床位是否有专科限制（针对急诊患者）

        Args:
            bed: 床位记录
            patient_type: 患者类型（emergency / general）

        Returns:
            True if bed has restrictions for the patient type
        """
        if patient_type != "emergency":
            return False

        special_flags = bed.get("special_flags", "") or ""
        if not special_flags:
            return False

        flags_lower = [f.strip().lower() for f in special_flags.split(",")]
        for flag in flags_lower:
            if flag in self.SPECIALTY_RESTRICTION_FLAGS:
                return True

        return False

    def compute_dept_availability(self, dept_name: str) -> Dict[str, Any]:
        """
        计算指定科室的床位可用性

        Args:
            dept_name: 科室名称

        Returns:
            科室可用性详情字典
        """
        dept_beds = self._dept_beds_index.get(dept_name, [])
        if not dept_beds:
            return {
                "dept": dept_name,
                "total": 0,
                "nominal_available": 0,
                "actual_available": 0,
                "unavailable_breakdown": {
                    "occupied": 0,
                    "reserved": 0,
                    "transferring": 0,
                    "infection_isolation": 0,
                    "specialty_restricted": 0,
                    "discharged_pending": 0,
                },
                "available_beds": [],
                "restricted_beds": [],
            }

        total = len(dept_beds)
        nominal_available = sum(1 for b in dept_beds if b.get("status") == "available")

        actual_available_count = 0
        available_beds = []
        restricted_beds = []

        unavailable_breakdown = {
            "occupied": 0,
            "reserved": 0,
            "transferring": 0,
            "infection_isolation": 0,
            "specialty_restricted": 0,
            "discharged_pending": 0,
        }

        for bed in dept_beds:
            status = bed.get("status", "")
            special_flags = bed.get("special_flags", "") or ""

            if status == "occupied":
                unavailable_breakdown["occupied"] += 1
                # 检查是否是已出院但状态未更新
                patient_id = bed.get("patient_id", "")
                if patient_id in self._discharged_patient_ids:
                    unavailable_breakdown["discharged_pending"] += 1
                    actual_available_count += 1
                    available_beds.append(bed["bed_no"])
            elif status == "reserved":
                unavailable_breakdown["reserved"] += 1
            elif status == "transferring":
                unavailable_breakdown["transferring"] += 1
            elif status == "available":
                # 进一步检查特殊标志
                flags_lower = [f.strip().lower() for f in special_flags.split(",") if f.strip()]

                has_infection = any(f in self.INFECTION_FLAGS for f in flags_lower)
                has_specialty_restriction = any(f in self.SPECIALTY_RESTRICTION_FLAGS for f in flags_lower)

                if has_infection:
                    unavailable_breakdown["infection_isolation"] += 1
                    restricted_beds.append(bed["bed_no"])
                elif has_specialty_restriction:
                    unavailable_breakdown["specialty_restricted"] += 1
                    restricted_beds.append(bed["bed_no"])
                    actual_available_count += 1  # 计入实际可用（有限制）
                    available_beds.append(bed["bed_no"])
                else:
                    actual_available_count += 1
                    available_beds.append(bed["bed_no"])

        return {
            "dept": dept_name,
            "total": total,
            "nominal_available": nominal_available,
            "actual_available": actual_available_count,
            "unavailable_breakdown": unavailable_breakdown,
            "available_beds": available_beds,
            "restricted_beds": restricted_beds,
        }

    def compute_all_depts(self) -> List[Dict[str, Any]]:
        """
        计算所有科室的床位可用性

        Returns:
            各科室可用性详情列表
        """
        results = []
        for dept_name in sorted(self._dept_beds_index.keys()):
            results.append(self.compute_dept_availability(dept_name))
        return results

    def get_emergency_admissible_depts(self) -> List[Dict[str, Any]]:
        """
        获取急诊可收治的科室列表（排除感染隔离和严重受限科室）

        Returns:
            可收治科室列表，按实际可用床位数降序
        """
        all_depts = self.compute_all_depts()
        admissible = []

        for dept_info in all_depts:
            breakdown = dept_info["unavailable_breakdown"]

            # 感染/隔离床位超过50% → 该科室不推荐收治急诊
            total = dept_info["total"]
            infection_count = breakdown["infection_isolation"]
            if total > 0 and infection_count / total > 0.5:
                continue

            # 有实际可用床位
            if dept_info["actual_available"] > 0:
                admissible.append(dept_info)

        # 按实际可用床位数降序
        admissible.sort(key=lambda x: x["actual_available"], reverse=True)
        return admissible

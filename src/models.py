"""Pydantic 数据模型 - 床位暗池检测系统"""
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class BedStatus(BaseModel):
    """床位状态模型"""
    dept: str = Field(description="科室名称")
    bed_no: str = Field(description="床位号")
    status: str = Field(description="床位状态：available/occupied/reserved/transferring")
    check_in_date: Optional[str] = Field(None, description="入住日期")
    patient_id: Optional[str] = Field(None, description="患者ID")
    special_flags: Optional[str] = Field(None, description="特殊标志（感染/隔离/专科限制等）")


class DischargeRecord(BaseModel):
    """出院记录模型"""
    patient_id: str = Field(description="患者ID")
    dept: str = Field(description="科室名称")
    discharge_time: Optional[str] = Field(None, description="实际出院时间")
    expected_discharge_time: Optional[str] = Field(None, description="预计出院时间")
    discharge_type: str = Field("", description="出院类型")
    notes: Optional[str] = Field(None, description="备注")


class TransferRecord(BaseModel):
    """转科记录模型"""
    patient_id: str = Field(description="患者ID")
    source_dept: str = Field(description="源科室")
    target_dept: str = Field(description="目标科室")
    transfer_time: Optional[str] = Field(None, description="转科时间")
    transfer_reason: Optional[str] = Field(None, description="转科原因")
    status: str = Field("", description="转科状态：pending/completed")


class UnavailableBreakdown(BaseModel):
    """不可用床位明细模型"""
    occupied: int = Field(0, description="占用中")
    reserved: int = Field(0, description="已预约")
    transferring: int = Field(0, description="转科中")
    infection_isolation: int = Field(0, description="感染/隔离")
    specialty_restricted: int = Field(0, description="专科限制")
    discharged_pending: int = Field(0, description="已出院待更新")


class DeptAvailability(BaseModel):
    """科室床位可用性模型"""
    dept: str = Field(description="科室名称")
    total: int = Field(0, description="总床位数")
    nominal_available: int = Field(0, description="名义可用床位")
    actual_available: int = Field(0, description="实际可用床位（考虑约束后）")
    unavailable_breakdown: UnavailableBreakdown = Field(
        default_factory=UnavailableBreakdown,
        description="不可用床位明细"
    )
    available_beds: List[str] = Field(default_factory=list, description="可用床位号列表")
    restricted_beds: List[str] = Field(default_factory=list, description="有限制的可用床位号列表")


class DarkPoolResult(BaseModel):
    """暗池检测结果模型"""
    dept: str = Field(description="科室名称")
    total: int = Field(0, description="总床位数")
    nominal_available: int = Field(0, description="名义可用床位")
    actual_available: int = Field(0, description="实际可用床位")
    gap_beds: int = Field(0, description="暗池床位数（名义-实际）")
    dark_pool_score: float = Field(0.0, description="暗池评分（0-10）")
    anomaly_flag: bool = Field(False, description="是否异常标记")
    unavailable_breakdown: Dict[str, int] = Field(
        default_factory=dict,
        description="不可用床位明细"
    )
    available_beds: List[str] = Field(default_factory=list, description="可用床位号列表")
    restricted_beds: List[str] = Field(default_factory=list, description="有限制床位号列表")
    timestamp: Optional[datetime] = Field(None, description="检测时间戳")

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            "dept": self.dept,
            "total": self.total,
            "nominal_available": self.nominal_available,
            "actual_available": self.actual_available,
            "gap_beds": self.gap_beds,
            "dark_pool_score": self.dark_pool_score,
            "anomaly_flag": self.anomaly_flag,
            "unavailable_breakdown": self.unavailable_breakdown,
            "available_beds": self.available_beds,
            "restricted_beds": self.restricted_beds,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
        }


class DarkPoolSummary(BaseModel):
    """暗池全局汇总模型"""
    total_gap_beds: int = Field(0, description="全院暗池床位总数")
    avg_dark_pool_score: float = Field(0.0, description="平均暗池评分")
    anomaly_dept_count: int = Field(0, description="异常科室数量")
    severity: str = Field("normal", description="整体严重程度：normal/mild/moderate/severe/critical")
    total_depts: int = Field(0, description="科室总数")


class RecommendationItem(BaseModel):
    """急诊流转建议模型"""
    dept: str = Field(description="科室名称")
    actual_available: int = Field(0, description="实际可用床位数")
    priority: int = Field(0, description="优先级（数字越小优先级越高）")
    reason: str = Field("", description="推荐原因")


class DashboardData(BaseModel):
    """Web看板数据模型"""
    dark_pool_results: List[DarkPoolResult] = Field(default_factory=list, description="暗池检测结果列表")
    dark_pool_summary: DarkPoolSummary = Field(default_factory=DarkPoolSummary, description="暗池全局汇总")
    dept_availability: List[DeptAvailability] = Field(default_factory=list, description="科室可用性列表")
    recommendations: List[RecommendationItem] = Field(default_factory=list, description="急诊流转建议")
    heatmap_data: Dict[str, Any] = Field(default_factory=dict, description="热力图数据")
    gantt_data: Dict[str, Any] = Field(default_factory=dict, description="甘特图数据")
    timestamp: Optional[datetime] = Field(None, description="数据生成时间戳")

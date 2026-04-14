"""暗池检测算法模块"""
from typing import Dict, List, Any, Optional
from datetime import datetime


class DarkPoolResult:
    """暗池检测结果数据类"""

    def __init__(
        self,
        dept: str,
        total: int,
        nominal_available: int,
        actual_available: int,
        gap_beds: int,
        dark_pool_score: float,
        anomaly_flag: bool,
        unavailable_breakdown: Dict[str, int],
        available_beds: List[str],
        restricted_beds: List[str],
        timestamp: Optional[datetime] = None,
    ):
        self.dept = dept
        self.total = total
        self.nominal_available = nominal_available
        self.actual_available = actual_available
        self.gap_beds = gap_beds
        self.dark_pool_score = dark_pool_score
        self.anomaly_flag = anomaly_flag
        self.unavailable_breakdown = unavailable_breakdown
        self.available_beds = available_beds
        self.restricted_beds = restricted_beds
        self.timestamp = timestamp or datetime.now()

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
            "timestamp": self.timestamp.isoformat(),
        }


class DarkPoolDetector:
    """
    暗池检测算法

    核心概念：
    - 名义剩余床位（nominal_available）：系统中状态为「可用」的床位数量
    - 实际可用床位（actual_available）：经过约束条件过滤后的真正可用床位
    - 暗池深度（gap_beds）：名义剩余 - 实际可用，代表「隐性不可用」床位

    暗池成因包括但不限于：
    - 感染/隔离标志导致的隐性占用
    - 专科限制导致急诊患者无法使用
    - 转科流程中的临时占用
    - 已出院但状态未及时更新的床位

    异常标记规则（anomaly_flag）：
    - 暗池深度超过阈值（默认 > 3 张）
    - 或暗池比例超过阈值（默认 > 30%）
    """

    # 默认异常阈值
    DEFAULT_GAP_THRESHOLD = 3  # 暗池床位数阈值
    DEFAULT_RATIO_THRESHOLD = 0.3  # 暗池比例阈值

    def __init__(
        self,
        availability_results: List[Dict[str, Any]],
        gap_threshold: Optional[int] = None,
        ratio_threshold: Optional[float] = None,
    ):
        """
        初始化暗池检测器

        Args:
            availability_results: AvailabilityEngine.compute_all_depts() 的输出结果
            gap_threshold: 暗池床位数异常阈值（默认 3）
            ratio_threshold: 暗池比例异常阈值（默认 0.3，即 30%）
        """
        self.availability_results = availability_results
        self.gap_threshold = gap_threshold or self.DEFAULT_GAP_THRESHOLD
        self.ratio_threshold = ratio_threshold or self.DEFAULT_RATIO_THRESHOLD

    def _compute_dark_pool_score(
        self,
        gap_beds: int,
        nominal_available: int,
    ) -> float:
        """
        计算暗池评分（0-10）

        评分规则：
        - 0-3 分：轻微暗池（gap <= 3 或 ratio <= 20%）
        - 4-6 分：中等暗池（gap 4-6 或 ratio 20%-40%）
        - 7-9 分：严重暗池（gap 7-10 或 ratio 40%-60%）
        - 10 分：极端暗池（gap > 10 或 ratio > 60%）

        Args:
            gap_beds: 暗池床位数
            nominal_available: 名义可用床位数

        Returns:
            暗池评分（0-10）
        """
        if nominal_available == 0:
            # 没有名义可用床位时，gap > 0 即为极端
            return 10.0 if gap_beds > 0 else 0.0

        ratio = gap_beds / nominal_available

        if gap_beds <= 1 and ratio <= 0.1:
            return 0.0
        elif gap_beds <= 3 and ratio <= 0.2:
            return round(3.0 * ratio / 0.2 + 0.5, 1)
        elif gap_beds <= 6 and ratio <= 0.4:
            base = 4.0
            ratio_over = (ratio - 0.2) / 0.2
            return round(base + 2.0 * ratio_over, 1)
        elif gap_beds <= 10 and ratio <= 0.6:
            base = 6.0
            ratio_over = (ratio - 0.4) / 0.2
            return round(base + 3.0 * ratio_over, 1)
        else:
            return 10.0

    def _is_anomaly(
        self,
        gap_beds: int,
        nominal_available: int,
    ) -> bool:
        """
        判断是否为异常

        异常条件（满足任一即触发）：
        1. 暗池床位数超过 gap_threshold
        2. 暗池比例超过 ratio_threshold

        Args:
            gap_beds: 暗池床位数
            nominal_available: 名义可用床位数

        Returns:
            True if anomaly detected
        """
        if gap_beds > self.gap_threshold:
            return True

        if nominal_available > 0:
            ratio = gap_beds / nominal_available
            if ratio > self.ratio_threshold:
                return True

        return False

    def detect(self) -> List[DarkPoolResult]:
        """
        执行暗池检测

        对每个科室计算：
        - gap_beds = nominal_available - actual_available
        - dark_pool_score：暗池严重程度评分（0-10）
        - anomaly_flag：是否触发异常标记

        Returns:
            各科室暗池检测结果列表，按暗池评分降序
        """
        results: List[DarkPoolResult] = []

        for dept_info in self.availability_results:
            dept = dept_info.get("dept", "")
            total = dept_info.get("total", 0)
            nominal_available = dept_info.get("nominal_available", 0)
            actual_available = dept_info.get("actual_available", 0)
            unavailable_breakdown = dept_info.get("unavailable_breakdown", {})
            available_beds = dept_info.get("available_beds", [])
            restricted_beds = dept_info.get("restricted_beds", [])

            # 暗池 = 名义可用 - 实际可用（约束条件吃掉的部分）
            gap_beds = max(0, nominal_available - actual_available)

            # 计算暗池评分
            dark_pool_score = self._compute_dark_pool_score(gap_beds, nominal_available)

            # 判断是否异常
            anomaly_flag = self._is_anomaly(gap_beds, nominal_available)

            result = DarkPoolResult(
                dept=dept,
                total=total,
                nominal_available=nominal_available,
                actual_available=actual_available,
                gap_beds=gap_beds,
                dark_pool_score=dark_pool_score,
                anomaly_flag=anomaly_flag,
                unavailable_breakdown=unavailable_breakdown,
                available_beds=available_beds,
                restricted_beds=restricted_beds,
            )
            results.append(result)

        # 按暗池评分降序排列，便于优先关注问题最大的科室
        results.sort(key=lambda x: x.dark_pool_score, reverse=True)
        return results

    def detect_as_dicts(self) -> List[Dict[str, Any]]:
        """执行检测并返回字典格式（便于序列化）"""
        return [r.to_dict() for r in self.detect()]

    def get_summary(self) -> Dict[str, Any]:
        """
        获取全局暗池汇总

        Returns:
            汇总信息，包含：
            - total_gap_beds：全院暗池床位总数
            - avg_dark_pool_score：平均暗池评分
            - anomaly_dept_count：异常科室数量
            - severity：整体严重程度（normal/mild/moderate/severe/critical）
        """
        results = self.detect()

        if not results:
            return {
                "total_gap_beds": 0,
                "avg_dark_pool_score": 0.0,
                "anomaly_dept_count": 0,
                "severity": "normal",
                "total_depts": 0,
            }

        total_gap = sum(r.gap_beds for r in results)
        avg_score = sum(r.dark_pool_score for r in results) / len(results)
        anomaly_count = sum(1 for r in results if r.anomaly_flag)

        # 严重程度判定
        if anomaly_count == 0 and avg_score < 2:
            severity = "normal"
        elif anomaly_count <= 1 and avg_score < 4:
            severity = "mild"
        elif anomaly_count <= 3 and avg_score < 6:
            severity = "moderate"
        elif anomaly_count <= 5 and avg_score < 8:
            severity = "severe"
        else:
            severity = "critical"

        return {
            "total_gap_beds": total_gap,
            "avg_dark_pool_score": round(avg_score, 2),
            "anomaly_dept_count": anomaly_count,
            "severity": severity,
            "total_depts": len(results),
        }

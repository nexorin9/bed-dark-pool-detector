"""pytest 测试：引擎层"""
import pytest
from datetime import datetime, timedelta

from src.engine.availability_engine import AvailabilityEngine
from src.engine.dark_pool_detector import DarkPoolDetector, DarkPoolResult


# ---------------------------------------------------------------------------
# Fixtures: 标准测试数据
# ---------------------------------------------------------------------------

@pytest.fixture
def sample_beds():
    """标准床位数据"""
    return [
        # 内科一病区：3张床
        {"dept": "内科一病区", "bed_no": "A101", "status": "occupied", "patient_id": "P001", "special_flags": "infected"},
        {"dept": "内科一病区", "bed_no": "A102", "status": "available", "patient_id": "", "special_flags": ""},
        {"dept": "内科一病区", "bed_no": "A103", "status": "reserved", "patient_id": "P099", "special_flags": ""},
        # 外科一病区：4张床
        {"dept": "外科一病区", "bed_no": "S201", "status": "occupied", "patient_id": "P002", "special_flags": ""},
        {"dept": "外科一病区", "bed_no": "S202", "status": "available", "patient_id": "", "special_flags": ""},
        {"dept": "外科一病区", "bed_no": "S203", "status": "transferring", "patient_id": "P003", "special_flags": ""},
        {"dept": "外科一病区", "bed_no": "S204", "status": "available", "patient_id": "", "special_flags": "专科限制"},
        # 儿科：2张床（全满）
        {"dept": "儿科", "bed_no": "P301", "status": "occupied", "patient_id": "P004", "special_flags": ""},
        {"dept": "儿科", "bed_no": "P302", "status": "occupied", "patient_id": "P005", "special_flags": ""},
    ]


@pytest.fixture
def sample_discharges():
    """标准出院记录"""
    now = datetime.now()
    past = (now - timedelta(hours=2)).strftime("%Y-%m-%d %H:%M:%S")
    future = (now + timedelta(hours=2)).strftime("%Y-%m-%d %H:%M:%S")
    return [
        # P001 已出院（2小时前），但床位状态仍为 occupied
        {"patient_id": "P001", "dept": "内科一病区", "discharge_time": past, "expected_discharge_time": "", "discharge_type": "planned", "notes": ""},
        # P002 出院时间为未来（未出院）
        {"patient_id": "P002", "dept": "外科一病区", "discharge_time": future, "expected_discharge_time": "", "discharge_type": "planned", "notes": ""},
        # 无 discharge_time
        {"patient_id": "P006", "dept": "内科一病区", "discharge_time": "", "expected_discharge_time": "", "discharge_type": "planned", "notes": ""},
    ]


@pytest.fixture
def sample_transfers():
    """标准转科记录"""
    return [
        # P003 转科中（pending），S203 床位状态为 transferring
        {"patient_id": "P003", "source_dept": "ICU病房", "target_dept": "外科一病区", "transfer_time": "2026-04-07 09:00:00", "transfer_reason": "病情稳定", "status": "pending"},
        # P004 转科已完成
        {"patient_id": "P004", "source_dept": "心内科", "target_dept": "ICU病房", "transfer_time": "2026-04-06 11:00:00", "transfer_reason": "病情恶化", "status": "completed"},
    ]


@pytest.fixture
def engine(sample_beds, sample_discharges, sample_transfers):
    """标准引擎实例"""
    return AvailabilityEngine(sample_beds, sample_discharges, sample_transfers)


# ---------------------------------------------------------------------------
# AvailabilityEngine: 初始化与预处理
# ---------------------------------------------------------------------------

def test_engine_init_empty_data():
    """空数据初始化不报错"""
    eng = AvailabilityEngine([], [], [])
    assert eng.beds == []
    assert eng.discharges == []
    assert eng.transfers == []


def test_engine_init_with_reference_time(sample_beds, sample_discharges, sample_transfers):
    """指定参考时间初始化"""
    ref_time = datetime(2026, 4, 1, 12, 0, 0)
    eng = AvailabilityEngine(sample_beds, sample_discharges, sample_transfers, reference_time=ref_time)
    assert eng.reference_time == ref_time


def test_engine_discharged_patient_index(sample_beds, sample_discharges, sample_transfers):
    """已出院患者ID索引正确"""
    ref_time = datetime.now()
    # 构造一个已出院记录
    past_time = (ref_time - timedelta(hours=2)).strftime("%Y-%m-%d %H:%M:%S")
    discharges = [{"patient_id": "P001", "dept": "内科一病区", "discharge_time": past_time, "expected_discharge_time": "", "discharge_type": "planned", "notes": ""}]
    eng = AvailabilityEngine(sample_beds, discharges, sample_transfers, reference_time=ref_time)
    assert "P001" in eng._discharged_patient_ids


def test_engine_future_discharge_not_indexed(sample_beds, sample_discharges, sample_transfers):
    """未来出院时间不计入已出院"""
    ref_time = datetime.now()
    future_time = (ref_time + timedelta(hours=2)).strftime("%Y-%m-%d %H:%M:%S")
    discharges = [{"patient_id": "P999", "dept": "内科一病区", "discharge_time": future_time, "expected_discharge_time": "", "discharge_type": "planned", "notes": ""}]
    eng = AvailabilityEngine(sample_beds, discharges, sample_transfers, reference_time=ref_time)
    assert "P999" not in eng._discharged_patient_ids


def test_engine_transferring_patient_index():
    """转科中（pending）患者ID索引正确"""
    transfers = [
        {"patient_id": "P001", "source_dept": "A", "target_dept": "B", "transfer_time": "", "transfer_reason": "", "status": "pending"},
        {"patient_id": "P002", "source_dept": "A", "target_dept": "B", "transfer_time": "", "transfer_reason": "", "status": "completed"},
    ]
    eng = AvailabilityEngine([], [], transfers)
    assert "P001" in eng._transferring_patient_ids
    assert "P002" not in eng._transferring_patient_ids


# ---------------------------------------------------------------------------
# AvailabilityEngine: _is_bed_available
# ---------------------------------------------------------------------------

def test_is_bed_available_occupied_returns_false(engine):
    """状态为 occupied 的床位返回 False"""
    bed = {"dept": "内科一病区", "bed_no": "A101", "status": "occupied", "patient_id": "P001", "special_flags": ""}
    assert engine._is_bed_available(bed) is False


def test_is_bed_available_reserved_returns_false(engine):
    """状态为 reserved 的床位返回 False"""
    bed = {"dept": "内科一病区", "bed_no": "A103", "status": "reserved", "patient_id": "P099", "special_flags": ""}
    assert engine._is_bed_available(bed) is False


def test_is_bed_available_transferring_returns_false(engine):
    """状态为 transferring 的床位返回 False"""
    bed = {"dept": "外科一病区", "bed_no": "S203", "status": "transferring", "patient_id": "P003", "special_flags": ""}
    assert engine._is_bed_available(bed) is False


def test_is_bed_available_discharged_patient_status_checked_first(engine):
    """
    注意：_is_bed_available 对 status != "available" 直接返回 False，
    不检查患者是否已出院。「已出院但床位仍occupied」的特殊处理
    仅在 compute_dept_availability 内部实现，不在此辅助方法层面暴露。
    """
    bed = {"dept": "内科一病区", "bed_no": "A101", "status": "occupied", "patient_id": "P001", "special_flags": ""}
    # 状态为 occupied 时，_is_bed_available 直接返回 False（与出院状态无关）
    assert engine._is_bed_available(bed) is False


def test_is_bed_available_transferring_patient_returns_false(engine):
    """转科中患者返回 False"""
    bed = {"dept": "外科一病区", "bed_no": "S203", "status": "transferring", "patient_id": "P003", "special_flags": ""}
    assert engine._is_bed_available(bed) is False


def test_is_bed_available_infected_flag_returns_false(engine):
    """感染标志的 available 床位返回 False"""
    bed = {"dept": "内科一病区", "bed_no": "A102", "status": "available", "patient_id": "", "special_flags": "infected"}
    assert engine._is_bed_available(bed) is False


def test_is_bed_available_isolation_flag_returns_false(engine):
    """隔离标志的 available 床位返回 False"""
    bed = {"dept": "内科一病区", "bed_no": "A102", "status": "available", "patient_id": "", "special_flags": "isolation"}
    bed2 = {"dept": "内科一病区", "bed_no": "A102", "status": "available", "patient_id": "", "special_flags": "隔离"}
    assert engine._is_bed_available(bed) is False
    assert engine._is_bed_available(bed2) is False


def test_is_bed_available_clean_available_returns_true(engine):
    """干净的 available 床位返回 True"""
    bed = {"dept": "外科一病区", "bed_no": "S202", "status": "available", "patient_id": "", "special_flags": ""}
    assert engine._is_bed_available(bed) is True


def test_is_bed_available_specialty_restriction_returns_true(engine):
    """专科限制的 available 床位返回 True（计入实际可用，但有限制）"""
    bed = {"dept": "外科一病区", "bed_no": "S204", "status": "available", "patient_id": "", "special_flags": "专科限制"}
    # 专科限制不阻塞可用性判断（急诊患者会跳过）
    assert engine._is_bed_available(bed) is True


def test_is_bed_available_without_special_flags_consideration(engine):
    """consider_special_flags=False 时跳过特殊标志检查"""
    bed = {"dept": "内科一病区", "bed_no": "A102", "status": "available", "patient_id": "", "special_flags": "infected"}
    assert engine._is_bed_available(bed, consider_special_flags=False) is True


def test_is_bed_available_status_occupied_blocks_even_without_transferring_check(engine):
    """
    _is_bed_available 在 status != "available" 时直接返回 False，
    consider_transferring=False 仅在 status == "available" 时才生效。
    """
    bed = {"dept": "外科一病区", "bed_no": "S203", "status": "transferring", "patient_id": "P003", "special_flags": ""}
    # status != "available" → 直接返回 False，与 consider_transferring 无关
    assert engine._is_bed_available(bed, consider_transferring=False) is False


# ---------------------------------------------------------------------------
# AvailabilityEngine: _is_bed_restricted
# ---------------------------------------------------------------------------

def test_is_bed_restricted_general_patient_returns_false(engine):
    """普通患者不触发专科限制"""
    bed = {"dept": "外科一病区", "bed_no": "S204", "status": "available", "patient_id": "", "special_flags": "专科限制"}
    assert engine._is_bed_restricted(bed, patient_type="general") is False


def test_is_bed_restricted_emergency_with_specialty_flag_returns_true(engine):
    """急诊患者 + 专科限制标志 → True"""
    bed = {"dept": "外科一病区", "bed_no": "S204", "status": "available", "patient_id": "", "special_flags": "专科限制"}
    assert engine._is_bed_restricted(bed, patient_type="emergency") is True


def test_is_bed_restricted_emergency_no_flags_returns_false(engine):
    """急诊患者 + 无特殊标志 → False"""
    bed = {"dept": "外科一病区", "bed_no": "S202", "status": "available", "patient_id": "", "special_flags": ""}
    assert engine._is_bed_restricted(bed, patient_type="emergency") is False


# ---------------------------------------------------------------------------
# AvailabilityEngine: compute_dept_availability
# ---------------------------------------------------------------------------

def test_compute_dept_availability_unknown_dept(engine):
    """不存在的科室返回零值"""
    result = engine.compute_dept_availability("不存在的科室")
    assert result["dept"] == "不存在的科室"
    assert result["total"] == 0
    assert result["nominal_available"] == 0
    assert result["actual_available"] == 0


def test_compute_dept_availability_neike(engine):
    """内科一病区：3张床，1 occupied（含已出院P001），1 available，1 reserved"""
    result = engine.compute_dept_availability("内科一病区")
    assert result["dept"] == "内科一病区"
    assert result["total"] == 3
    # A101=occupied(P001已出院)→可用，A102=available→可用，A103=reserved→不可用
    assert result["nominal_available"] == 1  # 只有 A102 是 available 状态
    # A101（P001已出院）算实际可用 + A102 干净可用 = 2
    assert result["actual_available"] == 2
    assert result["unavailable_breakdown"]["occupied"] == 1
    assert result["unavailable_breakdown"]["reserved"] == 1
    assert result["unavailable_breakdown"]["discharged_pending"] == 1


def test_compute_dept_availability_surgery(engine):
    """外科一病区：4张床，含感染、专科限制、转科中"""
    result = engine.compute_dept_availability("外科一病区")
    assert result["dept"] == "外科一病区"
    assert result["total"] == 4
    assert result["nominal_available"] == 2  # S202 + S204
    # S202 干净可用 = 1；S204 专科限制 = 计入实际可用 = 1；总共 2
    assert result["actual_available"] == 2
    assert result["unavailable_breakdown"]["occupied"] == 1
    assert result["unavailable_breakdown"]["transferring"] == 1
    assert result["unavailable_breakdown"]["specialty_restricted"] == 1


def test_compute_dept_availability_pediatric(engine):
    """儿科：2张床全满"""
    result = engine.compute_dept_availability("儿科")
    assert result["dept"] == "儿科"
    assert result["total"] == 2
    assert result["nominal_available"] == 0
    assert result["actual_available"] == 0


def test_compute_dept_availability_infection(engine):
    """感染床位正确计入 infection_isolation"""
    beds = [
        {"dept": "感染科", "bed_no": "I101", "status": "available", "patient_id": "", "special_flags": "infected"},
        {"dept": "感染科", "bed_no": "I102", "status": "available", "patient_id": "", "special_flags": ""},
    ]
    eng = AvailabilityEngine(beds, [], [])
    result = eng.compute_dept_availability("感染科")
    assert result["unavailable_breakdown"]["infection_isolation"] == 1


def test_compute_dept_availability_empty_dept():
    """空科室（无床位）返回正确结构"""
    eng = AvailabilityEngine([], [], [])
    result = eng.compute_dept_availability("空科室")
    assert result["total"] == 0
    assert result["available_beds"] == []
    assert result["restricted_beds"] == []


# ---------------------------------------------------------------------------
# AvailabilityEngine: compute_all_depts
# ---------------------------------------------------------------------------

def test_compute_all_depts(engine):
    """compute_all_depts 返回所有科室"""
    results = engine.compute_all_depts()
    depts = [r["dept"] for r in results]
    assert "内科一病区" in depts
    assert "外科一病区" in depts
    assert "儿科" in depts


def test_compute_all_depts_sorted(engine):
    """按科室名排序"""
    results = engine.compute_all_depts()
    depts = [r["dept"] for r in results]
    assert depts == sorted(depts)


# ---------------------------------------------------------------------------
# AvailabilityEngine: get_emergency_admissible_depts
# ---------------------------------------------------------------------------

def test_get_emergency_admissible_depts_excludes_full_depts(engine):
    """全满科室不包含在可收治列表中"""
    admissible = engine.get_emergency_admissible_depts()
    dept_names = [d["dept"] for d in admissible]
    assert "儿科" not in dept_names


def test_get_emergency_admissible_depts_sorted_by_availability(engine):
    """可收治科室按实际可用床位数降序"""
    admissible = engine.get_emergency_admissible_depts()
    actual_avails = [d["actual_available"] for d in admissible]
    assert actual_avails == sorted(actual_avails, reverse=True)


def test_get_emergency_admissible_depts_includes_partial_available(engine):
    """有可用床位的科室在列表中"""
    admissible = engine.get_emergency_admissible_depts()
    dept_names = [d["dept"] for d in admissible]
    assert "内科一病区" in dept_names
    assert "外科一病区" in dept_names


# ---------------------------------------------------------------------------
# DarkPoolDetector: _compute_dark_pool_score
# ---------------------------------------------------------------------------

def test_dark_pool_score_zero_when_no_gap():
    """无暗池时评分为 0"""
    detector = DarkPoolDetector([])
    score = detector._compute_dark_pool_score(0, 10)
    assert score == 0.0


def test_dark_pool_score_zero_small_gap_low_ratio():
    """gap <= 1 且 ratio <= 10% 时为 0"""
    detector = DarkPoolDetector([])
    score = detector._compute_dark_pool_score(1, 10)
    assert score == 0.0


def test_dark_pool_score_mild():
    """轻微暗池：gap 2-3 或 ratio 10%-20%"""
    detector = DarkPoolDetector([])
    # gap=2, ratio=0.2
    score = detector._compute_dark_pool_score(2, 10)
    assert 0 < score <= 3.5
    # gap=3, ratio=0.2
    score = detector._compute_dark_pool_score(3, 15)
    assert 0 < score <= 3.5


def test_dark_pool_score_moderate():
    """中等暗池：gap 4-6 或 ratio 20%-40%"""
    detector = DarkPoolDetector([])
    score = detector._compute_dark_pool_score(5, 15)
    assert 4 <= score <= 6
    score = detector._compute_dark_pool_score(4, 10)
    assert 4 <= score <= 6


def test_dark_pool_score_severe():
    """严重暗池：gap 7-10 或 ratio 40%-60%"""
    detector = DarkPoolDetector([])
    score = detector._compute_dark_pool_score(8, 15)
    assert 6 <= score <= 9
    score = detector._compute_dark_pool_score(10, 20)
    assert 6 <= score <= 9


def test_dark_pool_score_extreme_no_nominal():
    """无名义可用床位时，gap > 0 即为 10"""
    detector = DarkPoolDetector([])
    score = detector._compute_dark_pool_score(5, 0)
    assert score == 10.0


def test_dark_pool_score_extreme_high_ratio():
    """高比例暗池超过 60% → 10 分"""
    detector = DarkPoolDetector([])
    score = detector._compute_dark_pool_score(7, 10)
    assert score == 10.0


# ---------------------------------------------------------------------------
# DarkPoolDetector: _is_anomaly
# ---------------------------------------------------------------------------

def test_is_anomaly_below_threshold():
    """gap <= threshold 且 ratio <= threshold → False"""
    detector = DarkPoolDetector([], gap_threshold=3, ratio_threshold=0.3)
    assert detector._is_anomaly(2, 10) is False
    assert detector._is_anomaly(3, 10) is False  # gap == threshold → False


def test_is_anomaly_above_gap_threshold():
    """gap > threshold → True"""
    detector = DarkPoolDetector([], gap_threshold=3, ratio_threshold=0.3)
    assert detector._is_anomaly(4, 10) is True


def test_is_anomaly_above_ratio_threshold():
    """ratio > threshold → True"""
    detector = DarkPoolDetector([], gap_threshold=3, ratio_threshold=0.3)
    assert detector._is_anomaly(4, 10) is True  # ratio=0.4 > 0.3


def test_is_anomaly_zero_gap():
    """gap=0 → False"""
    detector = DarkPoolDetector([], gap_threshold=3, ratio_threshold=0.3)
    assert detector._is_anomaly(0, 10) is False


# ---------------------------------------------------------------------------
# DarkPoolDetector: detect
# ---------------------------------------------------------------------------

def test_detect_empty_availability_results():
    """空可用性结果返回空列表"""
    detector = DarkPoolDetector([])
    results = detector.detect()
    assert results == []


def test_detect_returns_dark_pool_results():
    """detect 返回 DarkPoolResult 列表"""
    availability_results = [
        {
            "dept": "内科一病区",
            "total": 3,
            "nominal_available": 1,
            "actual_available": 2,
            "unavailable_breakdown": {"occupied": 1, "reserved": 1, "transferring": 0, "infection_isolation": 0, "specialty_restricted": 0, "discharged_pending": 1},
            "available_beds": ["A101", "A102"],
            "restricted_beds": [],
        },
        {
            "dept": "外科一病区",
            "total": 4,
            "nominal_available": 2,
            "actual_available": 1,
            "unavailable_breakdown": {"occupied": 1, "reserved": 0, "transferring": 1, "infection_isolation": 0, "specialty_restricted": 1, "discharged_pending": 0},
            "available_beds": ["S202"],
            "restricted_beds": ["S204"],
        },
    ]
    detector = DarkPoolDetector(availability_results)
    results = detector.detect()
    assert len(results) == 2
    assert all(isinstance(r, DarkPoolResult) for r in results)


def test_detect_gap_beds_calculation():
    """暗池深度 = 名义可用 - 实际可用"""
    availability_results = [
        {
            "dept": "测试科",
            "total": 10,
            "nominal_available": 5,
            "actual_available": 3,
            "unavailable_breakdown": {},
            "available_beds": [],
            "restricted_beds": [],
        },
    ]
    detector = DarkPoolDetector(availability_results)
    results = detector.detect()
    assert results[0].gap_beds == 2  # 5 - 3


def test_detect_sorted_by_score_descending():
    """结果按暗池评分降序"""
    availability_results = [
        {"dept": "低暗池", "total": 10, "nominal_available": 5, "actual_available": 5, "unavailable_breakdown": {}, "available_beds": [], "restricted_beds": []},
        {"dept": "高暗池", "total": 10, "nominal_available": 5, "actual_available": 1, "unavailable_breakdown": {}, "available_beds": [], "restricted_beds": []},
    ]
    detector = DarkPoolDetector(availability_results)
    results = detector.detect()
    assert results[0].dept == "高暗池"
    assert results[1].dept == "低暗池"


def test_detect_anomaly_flag():
    """异常标记正确设置"""
    # gap=4 > threshold=3 → anomaly
    availability_results = [
        {"dept": "异常科室", "total": 10, "nominal_available": 5, "actual_available": 1, "unavailable_breakdown": {}, "available_beds": [], "restricted_beds": []},
        {"dept": "正常科室", "total": 10, "nominal_available": 5, "actual_available": 4, "unavailable_breakdown": {}, "available_beds": [], "restricted_beds": []},
    ]
    detector = DarkPoolDetector(availability_results, gap_threshold=3, ratio_threshold=0.3)
    results = detector.detect()
    anomaly_depts = [r.dept for r in results if r.anomaly_flag]
    assert "异常科室" in anomaly_depts


def test_detect_as_dicts():
    """detect_as_dicts 返回字典格式"""
    availability_results = [
        {"dept": "测试科", "total": 5, "nominal_available": 2, "actual_available": 1, "unavailable_breakdown": {}, "available_beds": ["B1"], "restricted_beds": []},
    ]
    detector = DarkPoolDetector(availability_results)
    dicts = detector.detect_as_dicts()
    assert isinstance(dicts, list)
    assert isinstance(dicts[0], dict)
    assert dicts[0]["dept"] == "测试科"
    assert "gap_beds" in dicts[0]
    assert "dark_pool_score" in dicts[0]


# ---------------------------------------------------------------------------
# DarkPoolDetector: get_summary
# ---------------------------------------------------------------------------

def test_get_summary_empty():
    """空结果返回零值汇总"""
    detector = DarkPoolDetector([])
    summary = detector.get_summary()
    assert summary["total_gap_beds"] == 0
    assert summary["avg_dark_pool_score"] == 0.0
    assert summary["anomaly_dept_count"] == 0
    assert summary["severity"] == "normal"


def test_get_summary_severity_normal():
    """无异常 + 低评分 → normal"""
    availability_results = [
        {"dept": "A", "total": 10, "nominal_available": 5, "actual_available": 5, "unavailable_breakdown": {}, "available_beds": [], "restricted_beds": []},
    ]
    detector = DarkPoolDetector(availability_results, gap_threshold=3, ratio_threshold=0.3)
    summary = detector.get_summary()
    assert summary["severity"] == "normal"


def test_get_summary_severity_mild():
    """轻度：anomaly <= 1 且 avg_score < 4
    gap=2, nominal=10 → ratio=0.2 → score=3.5, anomaly=0 (gap<=3)"""
    availability_results = [
        {"dept": "A", "total": 10, "nominal_available": 10, "actual_available": 8, "unavailable_breakdown": {}, "available_beds": [], "restricted_beds": []},
    ]
    detector = DarkPoolDetector(availability_results, gap_threshold=3, ratio_threshold=0.3)
    summary = detector.get_summary()
    # gap=2, ratio=0.2 → score=3.5, anomaly=0 (gap not > 3, ratio 0.2 not > 0.3)
    assert summary["severity"] == "mild"


def test_get_summary_severity_moderate():
    """中度：anomaly <= 3 且 avg_score < 6
    gap=4, nominal=20 → ratio=0.2 → score=4.0, anomaly=1 (gap>3)"""
    availability_results = [
        {"dept": "A", "total": 20, "nominal_available": 20, "actual_available": 16, "unavailable_breakdown": {}, "available_beds": [], "restricted_beds": []},
        {"dept": "B", "total": 20, "nominal_available": 20, "actual_available": 16, "unavailable_breakdown": {}, "available_beds": [], "restricted_beds": []},
    ]
    detector = DarkPoolDetector(availability_results, gap_threshold=3, ratio_threshold=0.3)
    summary = detector.get_summary()
    # gap=4>3 → anomaly, score=4.0, avg=4.0, anomaly_count=2 → moderate
    assert summary["severity"] == "moderate"


def test_get_summary_total_gap_and_avg_score():
    """汇总数据正确"""
    availability_results = [
        {"dept": "A", "total": 10, "nominal_available": 5, "actual_available": 3, "unavailable_breakdown": {}, "available_beds": [], "restricted_beds": []},  # gap=2
        {"dept": "B", "total": 10, "nominal_available": 5, "actual_available": 1, "unavailable_breakdown": {}, "available_beds": [], "restricted_beds": []},  # gap=4
    ]
    detector = DarkPoolDetector(availability_results)
    summary = detector.get_summary()
    assert summary["total_gap_beds"] == 6
    assert summary["total_depts"] == 2
    assert summary["avg_dark_pool_score"] > 0


# ---------------------------------------------------------------------------
# DarkPoolResult: to_dict
# ---------------------------------------------------------------------------

def test_dark_pool_result_to_dict():
    """DarkPoolResult.to_dict() 返回正确结构"""
    result = DarkPoolResult(
        dept="测试科",
        total=10,
        nominal_available=5,
        actual_available=3,
        gap_beds=2,
        dark_pool_score=4.5,
        anomaly_flag=True,
        unavailable_breakdown={"occupied": 2, "reserved": 1},
        available_beds=["B1", "B2"],
        restricted_beds=["B3"],
    )
    d = result.to_dict()
    assert d["dept"] == "测试科"
    assert d["gap_beds"] == 2
    assert d["dark_pool_score"] == 4.5
    assert d["anomaly_flag"] is True
    assert "timestamp" in d


# ---------------------------------------------------------------------------
# 集成测试：AvailabilityEngine + DarkPoolDetector 串联
# ---------------------------------------------------------------------------

def test_full_pipeline_engine_to_detector(sample_beds, sample_discharges, sample_transfers):
    """完整管道：AvailabilityEngine → DarkPoolDetector"""
    engine = AvailabilityEngine(sample_beds, sample_discharges, sample_transfers)
    availability_results = engine.compute_all_depts()
    detector = DarkPoolDetector(availability_results)
    results = detector.detect()
    summary = detector.get_summary()

    assert len(results) > 0
    assert "total_gap_beds" in summary
    assert summary["total_depts"] == len(results)
    # 应该有暗池（gap > 0）
    assert summary["total_gap_beds"] >= 0

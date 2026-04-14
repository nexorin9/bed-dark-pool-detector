"""pytest 测试：API 层"""
import os
import tempfile
import csv
import pytest
from datetime import datetime
from unittest.mock import patch, MagicMock

from fastapi.testclient import TestClient

from src.api.main import app
from src.adapters.data_loader import DataLoader


# ---------------------------------------------------------------------------
# Fixtures: 临时 CSV 数据
# ---------------------------------------------------------------------------

@pytest.fixture
def beds_csv():
    content = (
        "dept,bed_no,status,check_in_date,patient_id,special_flags\n"
        "内科一病区,A101,occupied,2026-03-15,P001,infected\n"
        "内科一病区,A102,available,,,\n"
        "内科一病区,A103,reserved,2026-04-10,P099,\n"
        "外科一病区,S201,occupied,2026-03-28,P002,\n"
        "外科一病区,S202,available,,,\n"
        "外科一病区,S203,transferring,P003,\n"
    )
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", delete=False, suffix=".csv") as f:
        f.write(content)
        return f.name


@pytest.fixture
def discharges_csv():
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    content = (
        f"patient_id,dept,discharge_time,expected_discharge_time,discharge_type,notes\n"
        f"P001,内科一病区,{now_str},,planned,测试出院\n"
        "P002,外科一病区,2020-01-01 10:00:00,2020-01-01 09:00:00,planned,旧记录\n"
        "P003,内科一病区,,2020-01-01 09:00:00,planned,无实际时间\n"
    )
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", delete=False, suffix=".csv") as f:
        f.write(content)
        return f.name


@pytest.fixture
def transfers_csv():
    content = (
        "patient_id,source_dept,target_dept,transfer_time,transfer_reason,status\n"
        "P001,外科一病区,内科一病区,2026-04-06 15:00:00,术后转科,completed\n"
        "P002,急诊留观区,心内科,2099-12-31 23:59:59,专科收治,pending\n"
        "P003,ICU病房,心内科,2026-04-07 09:00:00,病情稳定,pending\n"
        "P004,心内科,ICU病房,2026-04-06 11:00:00,病情恶化,completed\n"
    )
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", delete=False, suffix=".csv") as f:
        f.write(content)
        return f.name


@pytest.fixture
def data_dir(beds_csv, discharges_csv, transfers_csv):
    tmpdir = tempfile.mkdtemp()
    import shutil
    shutil.copy(beds_csv, os.path.join(tmpdir, "beds.csv"))
    shutil.copy(discharges_csv, os.path.join(tmpdir, "discharges.csv"))
    shutil.copy(transfers_csv, os.path.join(tmpdir, "transfers.csv"))
    for f in [beds_csv, discharges_csv, transfers_csv]:
        os.unlink(f)
    return tmpdir


@pytest.fixture
def client(data_dir):
    """创建 TestClient，使用临时数据目录"""
    # Patch DataLoader to always use our temp data_dir
    original_init = DataLoader.__init__

    def patched_init(self, data_dir_arg=None):
        original_init(self, data_dir)

    with patch.object(DataLoader, "__init__", patched_init):
        with TestClient(app) as c:
            yield c


# ---------------------------------------------------------------------------
# 健康检查端点
# ---------------------------------------------------------------------------

def test_health_check(client):
    """测试 /health 端点"""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["service"] == "bed-dark-pool-detector"
    assert "timestamp" in data


# ---------------------------------------------------------------------------
# 床位状态端点
# ---------------------------------------------------------------------------

def test_beds_endpoint_success(client):
    """测试 /api/beds 端点返回成功"""
    response = client.get("/api/beds")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert "departments" in data
    assert "timestamp" in data


def test_beds_endpoint_returns_dept_list(client):
    """测试 /api/beds 返回科室列表"""
    response = client.get("/api/beds")
    assert response.status_code == 200
    data = response.json()
    depts = [d["dept"] for d in data["departments"]]
    assert "内科一病区" in depts
    assert "外科一病区" in depts


def test_beds_endpoint_has_required_fields(client):
    """测试 /api/beds 返回数据包含所有必需字段"""
    response = client.get("/api/beds")
    assert response.status_code == 200
    data = response.json()
    for dept_data in data["departments"]:
        assert "dept" in dept_data
        assert "total" in dept_data
        assert "nominal_available" in dept_data
        assert "actual_available" in dept_data
        assert "gap_beds" in dept_data
        assert "dark_pool_score" in dept_data


def test_beds_endpoint_sorted_by_dark_pool_score(client):
    """测试 /api/beds 按暗池评分降序排列"""
    response = client.get("/api/beds")
    assert response.status_code == 200
    data = response.json()
    scores = [d["dark_pool_score"] for d in data["departments"]]
    assert scores == sorted(scores, reverse=True)


# ---------------------------------------------------------------------------
# 暗池分析端点
# ---------------------------------------------------------------------------

def test_dark_pool_endpoint_success(client):
    """测试 /api/dark-pool 端点返回成功"""
    response = client.get("/api/dark-pool")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert "departments" in data
    assert "summary" in data
    assert "timestamp" in data


def test_dark_pool_endpoint_has_required_fields(client):
    """测试 /api/dark-pool 返回数据包含所有必需字段"""
    response = client.get("/api/dark-pool")
    assert response.status_code == 200
    data = response.json()
    for dept_data in data["departments"]:
        assert "dept" in dept_data
        assert "gap_beds" in dept_data
        assert "dark_pool_score" in dept_data
        assert "anomaly_flag" in dept_data


def test_dark_pool_endpoint_summary_fields(client):
    """测试 /api/dark-pool 汇总信息包含所有字段"""
    response = client.get("/api/dark-pool")
    assert response.status_code == 200
    data = response.json()
    summary = data["summary"]
    assert "total_gap_beds" in summary
    assert "avg_dark_pool_score" in summary
    assert "anomaly_dept_count" in summary
    assert "severity" in summary
    assert "total_depts" in summary


# ---------------------------------------------------------------------------
# 急诊流转建议端点
# ---------------------------------------------------------------------------

def test_recommendations_endpoint_success(client):
    """测试 /api/recommendations 端点返回成功"""
    response = client.get("/api/recommendations")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert "recommendations" in data
    assert "timestamp" in data


def test_recommendations_endpoint_returns_list(client):
    """测试 /api/recommendations 返回建议列表"""
    response = client.get("/api/recommendations")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data["recommendations"], list)


def test_recommendations_endpoint_has_required_fields(client):
    """测试 /api/recommendations 返回数据包含所有必需字段"""
    response = client.get("/api/recommendations")
    assert response.status_code == 200
    data = response.json()
    for rec in data["recommendations"]:
        assert "dept" in rec
        assert "actual_available" in rec
        assert "priority" in rec
        assert "reason" in rec


def test_recommendations_endpoint_sorted_by_priority(client):
    """测试 /api/recommendations 按优先级排序"""
    response = client.get("/api/recommendations")
    assert response.status_code == 200
    data = response.json()
    priorities = [r["priority"] for r in data["recommendations"]]
    assert priorities == sorted(priorities)


# ---------------------------------------------------------------------------
# Web看板数据端点
# ---------------------------------------------------------------------------

def test_dashboard_endpoint_success(client):
    """测试 /api/dashboard 端点返回成功"""
    response = client.get("/api/dashboard")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert "data" in data
    assert "timestamp" in data


def test_dashboard_endpoint_contains_all_sections(client):
    """测试 /api/dashboard 返回数据包含所有区块"""
    response = client.get("/api/dashboard")
    assert response.status_code == 200
    data = response.json()["data"]
    assert "dark_pool_results" in data
    assert "dark_pool_summary" in data
    assert "dept_availability" in data
    assert "recommendations" in data
    assert "heatmap_data" in data
    assert "gantt_data" in data


def test_dashboard_summary_endpoint_success(client):
    """测试 /api/dashboard/summary 端点返回成功"""
    response = client.get("/api/dashboard/summary")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert "summary" in data


def test_dashboard_summary_has_required_fields(client):
    """测试 /api/dashboard/summary 返回数据包含所有必需字段"""
    response = client.get("/api/dashboard/summary")
    assert response.status_code == 200
    data = response.json()
    summary = data["summary"]
    assert "total_gap_beds" in summary
    assert "avg_dark_pool_score" in summary
    assert "anomaly_dept_count" in summary
    assert "severity" in summary
    assert "total_depts" in summary


# ---------------------------------------------------------------------------
# 错误处理
# ---------------------------------------------------------------------------

def test_health_check_returns_200_on_success(client):
    """健康检查在正常情况下返回 200"""
    response = client.get("/health")
    assert response.status_code == 200
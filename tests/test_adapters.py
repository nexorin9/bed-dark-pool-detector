"""pytest 测试：适配器层"""
import os
import tempfile
import csv
import pytest
from datetime import datetime

from src.adapters.base import BaseAdapter
from src.adapters.bed_status_adapter import BedStatusAdapter
from src.adapters.discharge_adapter import DischargeAdapter
from src.adapters.transfer_adapter import TransferAdapter
from src.adapters.adapter_factory import create_adapter, create_all_adapters
from src.adapters.data_loader import DataLoader


# ---------------------------------------------------------------------------
# Fixtures: 临时 CSV 文件
# ---------------------------------------------------------------------------

@pytest.fixture
def beds_csv():
    """创建临时 beds.csv"""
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
    """创建临时 discharges.csv"""
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    future_1h = (datetime.now().replace(microsecond=0)).strftime("%Y-%m-%d %H:%M:%S")
    # 计算1小时后
    future_1h_dt = datetime.now().replace(microsecond=0)
    future_1h = (future_1h_dt).strftime("%Y-%m-%d %H:%M:%S")
    content = (
        "patient_id,dept,discharge_time,expected_discharge_time,discharge_type,notes\n"
        f"P001,内科一病区,{future_1h},,planned,测试出院\n"
        "P002,外科一病区,2020-01-01 10:00:00,2020-01-01 09:00:00,planned,旧记录\n"
        "P003,内科一病区,,2020-01-01 09:00:00,planned,无实际时间\n"
    )
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", delete=False, suffix=".csv") as f:
        f.write(content)
        return f.name


@pytest.fixture
def transfers_csv():
    """创建临时 transfers.csv"""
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
def empty_csv():
    """创建空的 CSV（只有表头）"""
    content = "dept,bed_no,status,check_in_date,patient_id,special_flags\n"
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", delete=False, suffix=".csv") as f:
        f.write(content)
        return f.name


@pytest.fixture
def missing_csv():
    """返回不存在的文件路径"""
    return "/tmp/this_file_does_not_exist_12345.csv"


@pytest.fixture
def data_dir(beds_csv, discharges_csv, transfers_csv):
    """创建临时数据目录，内含三个 CSV"""
    tmpdir = tempfile.mkdtemp()
    # 把 beds_csv/discharges_csv/transfers_csv 复制到 tmpdir
    import shutil
    shutil.copy(beds_csv, os.path.join(tmpdir, "beds.csv"))
    shutil.copy(discharges_csv, os.path.join(tmpdir, "discharges.csv"))
    shutil.copy(transfers_csv, os.path.join(tmpdir, "transfers.csv"))
    return tmpdir


# ---------------------------------------------------------------------------
# BaseAdapter
# ---------------------------------------------------------------------------

def test_base_adapter_is_abstract(beds_csv):
    """BaseAdapter 不能直接实例化"""
    with pytest.raises(TypeError):
        BaseAdapter(beds_csv)


# ---------------------------------------------------------------------------
# BedStatusAdapter
# ---------------------------------------------------------------------------

def test_bed_status_adapter_fetch_all(beds_csv):
    adapter = BedStatusAdapter(beds_csv)
    records = adapter.fetch_all()
    assert len(records) == 6
    assert records[0]["dept"] == "内科一病区"
    assert records[0]["bed_no"] == "A101"
    assert records[0]["status"] == "occupied"
    assert records[0]["special_flags"] == "infected"


def test_bed_status_adapter_fetch_all_empty(empty_csv):
    adapter = BedStatusAdapter(empty_csv)
    records = adapter.fetch_all()
    assert records == []


def test_bed_status_adapter_fetch_all_missing(missing_csv):
    adapter = BedStatusAdapter(missing_csv)
    records = adapter.fetch_all()
    assert records == []


def test_bed_status_adapter_fetch_by_dept(beds_csv):
    adapter = BedStatusAdapter(beds_csv)
    records = adapter.fetch_by_dept("内科一病区")
    assert len(records) == 3
    assert all(r["dept"] == "内科一病区" for r in records)


def test_bed_status_adapter_fetch_by_dept_not_found(beds_csv):
    adapter = BedStatusAdapter(beds_csv)
    records = adapter.fetch_by_dept("不存在的科室")
    assert records == []


def test_bed_status_adapter_get_dept_summary(beds_csv):
    adapter = BedStatusAdapter(beds_csv)
    summary = adapter.get_dept_summary()
    assert "内科一病区" in summary
    assert summary["内科一病区"]["total"] == 3
    assert summary["内科一病区"]["occupied"] == 1
    assert summary["内科一病区"]["available"] == 1
    assert summary["内科一病区"]["reserved"] == 1
    assert "外科一病区" in summary
    assert summary["外科一病区"]["occupied"] == 1
    assert summary["外科一病区"]["available"] == 1
    assert summary["外科一病区"]["transferring"] == 1


def test_bed_status_adapter_parse_row_whitespace(beds_csv):
    """测试字段值的前后空格被正确去除"""
    content = (
        "dept,bed_no,status,check_in_date,patient_id,special_flags\n"
        "  内科一病区  , A101 , occupied , 2026-03-15 , P001 , infected \n"
    )
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", delete=False, suffix=".csv") as f:
        f.write(content)
        name = f.name
    adapter = BedStatusAdapter(name)
    records = adapter.fetch_all()
    assert records[0]["dept"] == "内科一病区"
    assert records[0]["bed_no"] == "A101"
    os.unlink(name)


# ---------------------------------------------------------------------------
# DischargeAdapter
# ---------------------------------------------------------------------------

def test_discharge_adapter_fetch_all(discharges_csv):
    adapter = DischargeAdapter(discharges_csv)
    records = adapter.fetch_all()
    assert len(records) == 3
    assert records[0]["patient_id"] == "P001"
    assert records[0]["dept"] == "内科一病区"


def test_discharge_adapter_fetch_all_empty(empty_csv):
    adapter = DischargeAdapter(empty_csv)
    records = adapter.fetch_all()
    assert records == []


def test_discharge_adapter_fetch_all_missing(missing_csv):
    adapter = DischargeAdapter(missing_csv)
    records = adapter.fetch_all()
    assert records == []


def test_discharge_adapter_fetch_by_dept(discharges_csv):
    adapter = DischargeAdapter(discharges_csv)
    records = adapter.fetch_by_dept("内科一病区")
    assert len(records) == 2
    assert all(r["dept"] == "内科一病区" for r in records)


def test_discharge_adapter_fetch_by_dept_not_found(discharges_csv):
    adapter = DischargeAdapter(discharges_csv)
    records = adapter.fetch_by_dept("不存在的科室")
    assert records == []


def test_discharge_adapter_get_dept_discharge_count(discharges_csv):
    adapter = DischargeAdapter(discharges_csv)
    counts = adapter.get_dept_discharge_count()
    assert counts["内科一病区"] == 2
    assert counts["外科一病区"] == 1


# ---------------------------------------------------------------------------
# TransferAdapter
# ---------------------------------------------------------------------------

def test_transfer_adapter_fetch_all(transfers_csv):
    adapter = TransferAdapter(transfers_csv)
    records = adapter.fetch_all()
    assert len(records) == 4
    assert records[0]["patient_id"] == "P001"
    assert records[0]["source_dept"] == "外科一病区"
    assert records[0]["target_dept"] == "内科一病区"


def test_transfer_adapter_fetch_all_empty(empty_csv):
    adapter = TransferAdapter(empty_csv)
    records = adapter.fetch_all()
    assert records == []


def test_transfer_adapter_fetch_all_missing(missing_csv):
    adapter = TransferAdapter(missing_csv)
    records = adapter.fetch_all()
    assert records == []


def test_transfer_adapter_fetch_by_dept_source(transfers_csv):
    adapter = TransferAdapter(transfers_csv)
    records = adapter.fetch_by_dept("外科一病区")
    assert len(records) == 1
    assert records[0]["source_dept"] == "外科一病区"


def test_transfer_adapter_fetch_by_dept_target(transfers_csv):
    adapter = TransferAdapter(transfers_csv)
    records = adapter.fetch_by_dept("心内科")
    assert len(records) == 3  # 2个目标科室+1个源科室
    assert any(r["target_dept"] == "心内科" for r in records)
    assert any(r["source_dept"] == "心内科" for r in records)


def test_transfer_adapter_fetch_by_dept_not_found(transfers_csv):
    adapter = TransferAdapter(transfers_csv)
    records = adapter.fetch_by_dept("不存在的科室")
    assert records == []


def test_transfer_adapter_get_pending_transfers(transfers_csv):
    adapter = TransferAdapter(transfers_csv)
    pending = adapter.get_pending_transfers()
    assert len(pending) == 2
    assert all(r["status"] == "pending" for r in pending)


def test_transfer_adapter_get_dept_transfer_out_count(transfers_csv):
    adapter = TransferAdapter(transfers_csv)
    counts = adapter.get_dept_transfer_out_count()
    assert counts["外科一病区"] == 1
    assert counts["急诊留观区"] == 1
    assert counts["ICU病房"] == 1
    assert counts["心内科"] == 1


def test_transfer_adapter_get_dept_transfer_in_count(transfers_csv):
    adapter = TransferAdapter(transfers_csv)
    counts = adapter.get_dept_transfer_in_count()
    assert counts["内科一病区"] == 1
    assert counts["心内科"] == 2
    assert counts["ICU病房"] == 1


# ---------------------------------------------------------------------------
# AdapterFactory
# ---------------------------------------------------------------------------

def test_create_adapter_bed_status(data_dir):
    adapter = create_adapter("bed_status", data_dir)
    assert isinstance(adapter, BedStatusAdapter)
    assert len(adapter.fetch_all()) == 6


def test_create_adapter_discharge(data_dir):
    adapter = create_adapter("discharge", data_dir)
    assert isinstance(adapter, DischargeAdapter)


def test_create_adapter_transfer(data_dir):
    adapter = create_adapter("transfer", data_dir)
    assert isinstance(adapter, TransferAdapter)


def test_create_adapter_invalid():
    with pytest.raises(ValueError) as exc_info:
        create_adapter("invalid_type")
    assert "Unknown adapter type" in str(exc_info.value)


def test_create_all_adapters(data_dir):
    adapters = create_all_adapters(data_dir)
    assert set(adapters.keys()) == {"bed_status", "discharge", "transfer"}
    assert isinstance(adapters["bed_status"], BedStatusAdapter)
    assert isinstance(adapters["discharge"], DischargeAdapter)
    assert isinstance(adapters["transfer"], TransferAdapter)


# ---------------------------------------------------------------------------
# DataLoader
# ---------------------------------------------------------------------------

def test_data_loader_load_all(data_dir):
    loader = DataLoader(data_dir)
    data = loader.load_all()
    assert "beds" in data
    assert "discharges" in data
    assert "transfers" in data
    assert len(data["beds"]) == 6
    assert len(data["discharges"]) == 3
    assert len(data["transfers"]) == 4


def test_data_loader_load_beds(data_dir):
    loader = DataLoader(data_dir)
    beds = loader.load_beds()
    assert len(beds) == 6


def test_data_loader_load_discharges(data_dir):
    loader = DataLoader(data_dir)
    discharges = loader.load_discharges()
    assert len(discharges) == 3


def test_data_loader_load_transfers(data_dir):
    loader = DataLoader(data_dir)
    transfers = loader.load_transfers()
    assert len(transfers) == 4


def test_data_loader_load_by_dept(data_dir):
    loader = DataLoader(data_dir)
    data = loader.load_by_dept("内科一病区")
    assert all(r["dept"] == "内科一病区" for r in data["beds"])
    assert all(r["dept"] == "内科一病区" for r in data["discharges"])


def test_data_loader_get_dept_list(data_dir):
    loader = DataLoader(data_dir)
    depts = loader.get_dept_list()
    assert "内科一病区" in depts
    assert "外科一病区" in depts


def test_data_loader_get_bed_summary(data_dir):
    loader = DataLoader(data_dir)
    summary = loader.get_bed_summary()
    assert "内科一病区" in summary
    assert summary["内科一病区"]["total"] == 3


def test_data_loader_get_pending_transfers(data_dir):
    loader = DataLoader(data_dir)
    pending = loader.get_pending_transfers()
    assert len(pending) == 2


def test_data_loader_reload(data_dir):
    loader = DataLoader(data_dir)
    old_beds = loader.load_beds()
    loader.reload()
    new_beds = loader.load_beds()
    assert old_beds == new_beds

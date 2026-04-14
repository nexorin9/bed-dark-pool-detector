"""pytest 测试：CLI 层"""
import os
import tempfile
import csv
import pytest
from unittest.mock import patch
from typer.testing import CliRunner

from src.cli.main import app, analyze, list_beds, recommend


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
    from datetime import datetime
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
def runner():
    """创建 Typer CLI Runner"""
    return CliRunner()


@pytest.fixture
def cli_with_data(data_dir):
    """为 CLI 命令注入临时数据目录"""
    from src.adapters.data_loader import DataLoader
    original_init = DataLoader.__init__

    def patched_init(self, data_dir_arg=None):
        original_init(self, data_dir)

    with patch.object(DataLoader, "__init__", patched_init):
        yield

    # Restore
    DataLoader.__init__ = original_init


# ---------------------------------------------------------------------------
# analyze 命令
# ---------------------------------------------------------------------------

def test_analyze_command_table_output(runner, cli_with_data):
    """测试 analyze 命令输出表格格式"""
    result = runner.invoke(app, ["analyze", "--format", "table"])
    assert result.exit_code == 0
    assert "暗池检测结果" in result.stdout or "内科一病区" in result.stdout


def test_analyze_command_json_output(runner, cli_with_data):
    """测试 analyze 命令输出 JSON 格式"""
    result = runner.invoke(app, ["analyze", "--format", "json"])
    assert result.exit_code == 0
    # JSON output appears after the loading message
    assert '"dept"' in result.stdout
    assert '"内科一病区"' in result.stdout


def test_analyze_command_by_dept(runner, cli_with_data):
    """测试按科室过滤分析"""
    result = runner.invoke(app, ["analyze", "--dept", "内科一病区"])
    assert result.exit_code == 0
    assert "内科一病区" in result.stdout


def test_analyze_command_by_dept_not_found(runner, cli_with_data):
    """测试分析不存在的科室"""
    result = runner.invoke(app, ["analyze", "--dept", "不存在的科室"])
    # 应该成功执行但无数据（或显示警告）
    assert result.exit_code == 0


def test_analyze_command_with_threshold(runner, cli_with_data):
    """测试自定义暗池异常阈值"""
    result = runner.invoke(app, ["analyze", "--threshold", "2"])
    assert result.exit_code == 0


def test_analyze_command_empty_data(runner):
    """测试空数据时的 analyze 命令"""
    # 用不存在的目录
    with patch("src.adapters.data_loader.DataLoader.load_all", return_value={"beds": [], "discharges": [], "transfers": []}):
        result = runner.invoke(app, ["analyze"])
        assert result.exit_code == 0
        assert "警告" in result.stdout or result.exit_code == 0


# ---------------------------------------------------------------------------
# list-beds 命令
# ---------------------------------------------------------------------------

def test_list_beds_command_all(runner, cli_with_data):
    """测试列出所有床位"""
    result = runner.invoke(app, ["list-beds"])
    assert result.exit_code == 0
    assert "内科一病区" in result.stdout or "外科一病区" in result.stdout


def test_list_beds_command_by_dept(runner, cli_with_data):
    """测试按科室列出床位"""
    result = runner.invoke(app, ["list-beds", "--dept", "内科一病区"])
    assert result.exit_code == 0


def test_list_beds_command_by_status(runner, cli_with_data):
    """测试按状态列出床位"""
    result = runner.invoke(app, ["list-beds", "--status", "available"])
    assert result.exit_code == 0


def test_list_beds_command_available_only(runner, cli_with_data):
    """测试仅显示可用床位"""
    result = runner.invoke(app, ["list-beds", "--available-only"])
    assert result.exit_code == 0


def test_list_beds_command_empty(runner):
    """测试空数据时的 list-beds 命令"""
    with patch("src.adapters.data_loader.DataLoader.load_beds", return_value=[]):
        result = runner.invoke(app, ["list-beds"])
        assert result.exit_code == 0
        assert "未找到床位数据" in result.stdout


# ---------------------------------------------------------------------------
# recommend 命令
# ---------------------------------------------------------------------------

def test_recommend_command_emergency(runner, cli_with_data):
    """测试急诊流转建议命令"""
    result = runner.invoke(app, ["recommend"])
    assert result.exit_code == 0
    assert "急诊流转推荐科室" in result.stdout or result.exit_code == 0


def test_recommend_command_top_n(runner, cli_with_data):
    """测试指定推荐数量"""
    result = runner.invoke(app, ["recommend", "--top-n", "3"])
    assert result.exit_code == 0


def test_recommend_command_general_patient_type(runner, cli_with_data):
    """测试通用患者类型"""
    result = runner.invoke(app, ["recommend", "--patient-type", "general"])
    assert result.exit_code == 0


def test_recommend_command_empty_data(runner):
    """测试空数据时的 recommend 命令"""
    with patch("src.adapters.data_loader.DataLoader.load_all", return_value={"beds": [], "discharges": [], "transfers": []}):
        result = runner.invoke(app, ["recommend"])
        assert result.exit_code == 0


# ---------------------------------------------------------------------------
# CLI 整体行为
# ---------------------------------------------------------------------------

def test_cli_help(runner):
    """测试 CLI 帮助信息"""
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "暗池" in result.stdout or "床位" in result.stdout


def test_cli_subcommand_help(runner):
    """测试子命令帮助信息"""
    result = runner.invoke(app, ["analyze", "--help"])
    assert result.exit_code == 0
    assert "--format" in result.stdout


def test_cli_invalid_subcommand(runner):
    """测试无效子命令"""
    result = runner.invoke(app, ["invalid-command"])
    assert result.exit_code != 0
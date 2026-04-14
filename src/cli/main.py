"""CLI 主程序 - 床位供需「暗池」分析"""
import typer
from typing import Optional
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich import print as rprint

from src.adapters.data_loader import DataLoader
from src.engine.availability_engine import AvailabilityEngine
from src.engine.dark_pool_detector import DarkPoolDetector

app = typer.Typer(
    name="bed-dark-pool-detector",
    help="床位供需「暗池」实时发现与急诊流转优化系统",
)
console = Console()


@app.command()
def analyze(
    format: str = typer.Option("table", "--format", "-f", help="输出格式：table/json"),
    dept: Optional[str] = typer.Option(None, "--dept", "-d", help="仅分析指定科室"),
    threshold: Optional[int] = typer.Option(None, "--threshold", "-t", help="暗池异常阈值（床位数）"),
):
    """
    执行暗池分析，输出各科室暗池检测结果

    Args:
        format: 输出格式（table 或 json）
        dept: 可选，指定科室名称
        threshold: 可选，自定义暗池异常阈值
    """
    console.print("[bold blue]正在加载数据...[/bold blue]")

    try:
        data_loader = DataLoader()
        all_data = data_loader.load_all()

        beds = all_data["beds"]
        discharges = all_data["discharges"]
        transfers = all_data["transfers"]

        if not beds:
            console.print("[yellow]警告：未找到床位数据[/yellow]")
            return

        # 计算可用性
        engine = AvailabilityEngine(beds, discharges, transfers)
        availability_results = engine.compute_all_depts()

        # 过滤科室（如果指定了）
        if dept:
            availability_results = [r for r in availability_results if r["dept"] == dept]

        # 检测暗池
        detector_kwargs = {}
        if threshold is not None:
            detector_kwargs["gap_threshold"] = threshold

        detector = DarkPoolDetector(availability_results, **detector_kwargs)
        results = detector.detect()

        if format == "json":
            import json
            output = [r.to_dict() for r in results]
            console.print(json.dumps(output, ensure_ascii=False, indent=2))
        else:
            _print_analysis_table(results, detector)

    except Exception as e:
        console.print(f"[bold red]错误：{e}[/bold red]")
        raise typer.Exit(1)


def _print_analysis_table(results, detector: DarkPoolDetector):
    """打印分析结果表格"""
    table = Table(title="科室暗池检测结果")

    table.add_column("科室", style="cyan")
    table.add_column("总床位", justify="right")
    table.add_column("名义可用", justify="right", style="green")
    table.add_column("实际可用", justify="right", style="blue")
    table.add_column("暗池深度", justify="right", style="red")
    table.add_column("暗池评分", justify="right")
    table.add_column("异常", justify="center")

    for result in results:
        anomaly = "⚠️" if result.anomaly_flag else "✓"
        table.add_row(
            result.dept,
            str(result.total),
            str(result.nominal_available),
            str(result.actual_available),
            str(result.gap_beds),
            f"{result.dark_pool_score:.1f}",
            anomaly,
        )

    console.print(table)

    # 打印汇总信息
    summary = detector.get_summary()
    summary_text = (
        f"全院暗池床位总数：{summary['total_gap_beds']} | "
        f"平均暗池评分：{summary['avg_dark_pool_score']:.1f} | "
        f"异常科室数：{summary['anomaly_dept_count']} | "
        f"整体严重程度：{summary['severity']}"
    )
    console.print(Panel(summary_text, title="汇总", style="bold"))


@app.command()
def list_beds(
    dept: Optional[str] = typer.Option(None, "--dept", "-d", help="科室名称"),
    status: Optional[str] = typer.Option(None, "--status", "-s", help="床位状态过滤"),
    available_only: bool = typer.Option(False, "--available-only", help="仅显示可用床位"),
):
    """
    列出床位状态

    Args:
        dept: 可选，按科室过滤
        status: 可选，按状态过滤（available/occupied/reserved/transferring）
        available_only: 仅显示可用床位
    """
    console.print("[bold blue]正在加载床位数据...[/bold blue]")

    try:
        data_loader = DataLoader()
        beds = data_loader.load_beds()

        if not beds:
            console.print("[yellow]未找到床位数据[/yellow]")
            return

        # 应用过滤
        if dept:
            beds = [b for b in beds if b.get("dept") == dept]
        if status:
            beds = [b for b in beds if b.get("status") == status]
        if available_only:
            beds = [b for b in beds if b.get("status") == "available"]

        # 按科室分组
        from collections import defaultdict
        by_dept = defaultdict(list)
        for bed in beds:
            by_dept[bed["dept"]].append(bed)

        for dept_name in sorted(by_dept.keys()):
            dept_beds = by_dept[dept_name]
            table = Table(title=f"科室：{dept_name}（共 {len(dept_beds)} 张床位）")

            table.add_column("床位号", style="cyan")
            table.add_column("状态", style="yellow")
            table.add_column("患者ID", style="dim")
            table.add_column("特殊标志", style="red")

            for bed in dept_beds:
                table.add_row(
                    bed.get("bed_no", "-"),
                    bed.get("status", "-"),
                    bed.get("patient_id", "-") or "-",
                    bed.get("special_flags", "") or "-",
                )

            console.print(table)

    except Exception as e:
        console.print(f"[bold red]错误：{e}[/bold red]")
        raise typer.Exit(1)


@app.command()
def recommend(
    patient_type: str = typer.Option("emergency", "--patient-type", help="患者类型：emergency/general"),
    top_n: int = typer.Option(5, "--top-n", help="推荐科室数量"),
):
    """
    根据当前暗池分析，返回急诊患者最优收治科室建议

    Args:
        patient_type: 患者类型（emergency 或 general）
        top_n: 推荐科室数量
    """
    console.print(f"[bold blue]正在分析急诊流转建议（{patient_type}）...[/bold blue]")

    try:
        data_loader = DataLoader()
        all_data = data_loader.load_all()

        beds = all_data["beds"]
        discharges = all_data["discharges"]
        transfers = all_data["transfers"]

        if not beds:
            console.print("[yellow]未找到床位数据[/yellow]")
            return

        # 计算可用性
        engine = AvailabilityEngine(beds, discharges, transfers)

        # 获取急诊可收治科室
        admissible_depts = engine.get_emergency_admissible_depts()

        if not admissible_depts:
            console.print("[yellow]当前无符合急诊收治条件的科室[/yellow]")
            return

        # 暗池检测
        detector = DarkPoolDetector(admissible_depts)
        results = detector.detect()

        # 按实际可用床位数排序（已在 get_emergency_admissible_depts 中排序）
        # 过滤掉暗池评分过高的科室
        safe_depts = [r for r in results if r.dark_pool_score < 7][:top_n]

        if not safe_depts:
            console.print("[yellow]当前无足够安全的科室推荐[/yellow]")
            return

        table = Table(title="急诊流转推荐科室")

        table.add_column("优先级", justify="right", style="green")
        table.add_column("科室", style="cyan")
        table.add_column("实际可用", justify="right", style="blue")
        table.add_column("暗池评分", justify="right", style="red")
        table.add_column("推荐原因", style="white")

        for priority, result in enumerate(safe_depts, 1):
            if result.dark_pool_score < 3:
                reason = "暗池低，床位真实可用"
            elif result.dark_pool_score < 5:
                reason = "暗池中等，基本可用"
            else:
                reason = "暗池评分较高，谨慎使用"

            table.add_row(
                str(priority),
                result.dept,
                str(result.actual_available),
                f"{result.dark_pool_score:.1f}",
                reason,
            )

        console.print(table)
        console.print(f"\n[dim]提示：实际收治决策应结合患者病情、科室专科能力等因素综合判断[/dim]")

    except Exception as e:
        console.print(f"[bold red]错误：{e}[/bold red]")
        raise typer.Exit(1)


if __name__ == "__main__":
    app()
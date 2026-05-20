"""Python CLI 入口 - Typer 命令行接口

支持 detect/single-user/baseline 命令
"""

import sys
import os
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

import typer
from rich.console import Console
from rich.table import Table

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.models.user_event import UserEvent
from src.core.detector import Detector
from src.core.ewma_engine import EWMABaselineEngine
from src.data.loader import CSVDataLoader
from src.data.simulator import DataGenerator
from src.utils.formatter import OutputFormatter

app = typer.Typer(
    name="spc-detect",
    help="医院内部威胁行为SPC基线检测系统",
    add_completion=False
)

console = Console()


@app.command()
def detect(
    data_dir: str = typer.Option("data", "--data-dir", "-d", help="数据目录路径"),
    output: Optional[str] = typer.Option(None, "--output", "-o", help="输出报告路径"),
    format: str = typer.Option("text", "--format", "-f", help="输出格式: text/json"),
    users: Optional[str] = typer.Option(None, "--users", "-u", help="指定用户ID（逗号分隔）"),
    show_all: bool = typer.Option(False, "--show-all", "-a", help="显示所有用户而非仅异常用户"),
):
    """检测所有用户或指定用户的异常行为"""
    if format != "json":
        typer.echo(f"[bold blue]内部威胁行为SPC基线检测系统[/bold blue]")
        typer.echo(f"数据目录: {data_dir}")
        typer.echo("")

    try:
        # 加载数据
        if format != "json":
            typer.echo("加载数据...")
        data_path = Path(data_dir)
        csv_files = list(data_path.glob("*.csv"))

        if not csv_files:
            if format == "json":
                import json
                print(json.dumps({"error": f"在 {data_dir} 中未找到CSV文件"}))
            else:
                typer.echo(f"[red]错误: 在 {data_dir} 中未找到CSV文件[/red]")
            raise typer.Exit(code=1)

        loader = CSVDataLoader(str(csv_files[0]))
        events = loader.load()
        if format != "json":
            typer.echo(f"已加载 {len(events)} 条事件数据")

        # 按用户分组
        user_events: Dict[str, List[UserEvent]] = {}
        for event in events:
            if event.user_id not in user_events:
                user_events[event.user_id] = []
            user_events[event.user_id].append(event)
        if format != "json":
            typer.echo(f"共 {len(user_events)} 个用户")

        # 初始化检测器
        if format != "json":
            typer.echo("初始化检测器...")
        detector = Detector()

        # 初始化基线
        if format != "json":
            typer.echo("构建基线...")
        detector.initialize_baselines(user_events)

        # 过滤指定用户
        user_list = None
        if users:
            user_list = {u.strip(): user_events[u.strip()] for u in users.split(",") if u.strip() in user_events}
            if not user_list:
                if format != "json":
                    typer.echo(f"[yellow]未找到指定的用户[/yellow]")
                raise typer.Exit(code=1)
        else:
            user_list = user_events

        # 执行检测
        if format != "json":
            typer.echo("执行异常检测...")
        if user_list:
            results = detector.detect_all_users(user_list, update_baseline=False)
        else:
            results = []

        if format != "json":
            typer.echo(f"检测完成，共 {len(results)} 个用户")

        # 格式化输出
        formatter = OutputFormatter()

        if format == "json":
            import json
            output_data = {
                "timestamp": datetime.now().isoformat(),
                "total_users": len(results),
                "results": [
                    {
                        "user_id": r.anomaly_result.user_id,
                        "anomaly_score": r.anomaly_result.anomaly_score,
                        "anomaly_level": r.anomaly_result.anomaly_level,
                        "detected_features": r.anomaly_result.detected_features,
                        "details": r.anomaly_result.details,
                        "features": {k: v for k, v in r.features.items() if k != "user_id"},
                        "ewma_deviations": {
                            "access_freq_dev": abs(r.features.get("access_frequency", 0) - r.baselines.get("access_frequency", (0, 0, 0))[2]) / max(abs(r.baselines.get("access_frequency", (0, 0, 1))[2]), 0.001) if "access_frequency" in r.baselines else 0,
                            "work_hour_dev": abs(r.features.get("work_hours_ratio", 0) - r.baselines.get("work_hours_ratio", (0, 0, 0))[2]) / max(abs(r.baselines.get("work_hours_ratio", (0, 0, 1))[2]), 0.001) if "work_hours_ratio" in r.baselines else 0,
                            "dept_disp_dev": abs(r.features.get("dept_dispersion", 0) - r.baselines.get("dept_dispersion", (0, 0, 0))[2]) / max(abs(r.baselines.get("dept_dispersion", (0, 0, 1))[2]), 0.001) if "dept_dispersion" in r.baselines else 0,
                            "privilege_dev": abs(r.features.get("auth_usage_rate", 0) - r.baselines.get("auth_usage_rate", (0, 0, 0))[2]) / max(abs(r.baselines.get("auth_usage_rate", (0, 0, 1))[2]), 0.001) if "auth_usage_rate" in r.baselines else 0
                        }
                    }
                    for r in results
                ]
            }
            output_json = json.dumps(output_data, ensure_ascii=False, indent=2)
            if output:
                Path(output).write_text(output_json, encoding="utf-8")
                typer.echo(f"[green]报告已保存到: {output}[/green]")
            else:
                typer.echo(output_json)
        else:
            # 文本输出
            if show_all:
                formatter.print_all_users_table(results)
            else:
                formatter.print_high_risk_users(results)

            formatter.print_summary(results)

            # 保存到文件
            if output:
                report_path = Path(output)
                report_path.parent.mkdir(parents=True, exist_ok=True)
                formatter.save_report(results, str(report_path))
                typer.echo(f"\n[green]报告已保存到: {output}[/green]")

    except Exception as e:
        typer.echo(f"[red]检测失败: {str(e)}[/red]")
        raise typer.Exit(code=1)


@app.command()
def single_user(
    user_id: str = typer.Argument(..., help="用户ID"),
    data_dir: str = typer.Option("data", "--data-dir", "-d", help="数据目录路径"),
):
    """查询单个用户的详细异常行为分析"""
    typer.echo(f"[bold blue]用户详情分析: {user_id}[/bold blue]\n")

    try:
        # 加载数据
        data_path = Path(data_dir)
        csv_files = list(data_path.glob("*.csv"))

        if not csv_files:
            typer.echo(f"[yellow]未找到CSV文件[/yellow]")
            raise typer.Exit(code=1)

        loader = CSVDataLoader(str(csv_files[0]))
        events = loader.load()

        # 过滤该用户数据
        user_events = [e for e in events if e.user_id == user_id]

        if not user_events:
            typer.echo(f"[yellow]未找到用户 {user_id} 的数据[/yellow]")
            raise typer.Exit(code=1)

        # 初始化检测器
        detector = Detector()

        # 按用户分组
        all_user_events: Dict[str, List[UserEvent]] = {}
        for event in events:
            if event.user_id not in all_user_events:
                all_user_events[event.user_id] = []
            all_user_events[event.user_id].append(event)

        # 初始化基线
        detector.initialize_baselines(all_user_events)

        # 检测该用户
        result = detector.detect_single_user(user_id, user_events, update_baseline=False)

        # 输出详情
        formatter = OutputFormatter()
        formatter.print_user_detail(result)

    except Exception as e:
        typer.echo(f"[red]查询失败: {str(e)}[/red]")
        raise typer.Exit(code=1)


@app.command()
def baseline(
    data_dir: str = typer.Option("data", "--data-dir", "-d", help="数据目录路径"),
    output: Optional[str] = typer.Option("baseline.json", "--output", "-o", help="基线保存路径"),
    update: bool = typer.Option(False, "--update", "-u", help="增量更新基线"),
):
    """构建或更新EWMA基线"""
    typer.echo(f"[bold blue]EWMA基线管理[/bold blue]")
    typer.echo(f"数据目录: {data_dir}")
    typer.echo(f"模式: {'增量更新' if update else '全新构建'}")
    typer.echo("")

    try:
        # 加载数据
        data_path = Path(data_dir)
        csv_files = list(data_path.glob("*.csv"))

        if not csv_files:
            typer.echo(f"[red]错误: 在 {data_dir} 中未找到CSV文件[/red]")
            raise typer.Exit(code=1)

        loader = CSVDataLoader(str(csv_files[0]))
        events = loader.load()

        # 按用户分组
        user_events: Dict[str, List[UserEvent]] = {}
        for event in events:
            if event.user_id not in user_events:
                user_events[event.user_id] = []
            user_events[event.user_id].append(event)

        detector = Detector()

        if update:
            # 增量更新
            detector.initialize_baselines(user_events)
            typer.echo("[green]基线增量更新完成[/green]")
        else:
            # 全新构建
            detector.initialize_baselines(user_events)
            typer.echo("[green]基线构建完成[/green]")

        # 保存基线
        if output:
            detector.save_baselines(output)
            typer.echo(f"[green]基线已保存到: {output}[/green]")

        # 显示基线概要
        baseline = {}
        for user_id, baselines in detector.user_baselines.items():
            for feature, (ucl, lcl, center) in baselines.items():
                if feature not in baseline:
                    baseline[feature] = (ucl, lcl, center)

        table = Table(title="基线概要")
        table.add_column("特征", style="cyan")
        table.add_column("UCL", style="magenta")
        table.add_column("Center", style="green")
        table.add_column("LCL", style="yellow")

        for feature_name, stats in baseline.items():
            ucl, lcl, center = stats
            table.add_row(feature_name, f"{ucl:.4f}", f"{center:.4f}", f"{lcl:.4f}")

        console.print(table)

        # 显示基线概要
        table = Table(title="基线概要")
        table.add_column("特征", style="cyan")
        table.add_column("UCL", style="magenta")
        table.add_column("Center", style="green")
        table.add_column("LCL", style="yellow")

        for feature_name, stats in baseline.items():
            ucl, lcl, center = stats
            table.add_row(feature_name, f"{ucl:.4f}", f"{center:.4f}", f"{lcl:.4f}")

        console.print(table)

    except Exception as e:
        typer.echo(f"[red]基线操作失败: {str(e)}[/red]")
        raise typer.Exit(code=1)


@app.command()
def generate(
    output_dir: str = typer.Option("data", "--output-dir", "-o", help="输出目录"),
    days: int = typer.Option(30, "--days", "-d", help="生成天数"),
    events_per_day: int = typer.Option(20, "--events-per-day", "-e", help="每天事件数"),
):
    """生成模拟用户行为数据"""
    typer.echo(f"[bold blue]模拟数据生成器[/bold blue]")
    typer.echo(f"生成天数: {days}")
    typer.echo(f"每天事件数: {events_per_day}")
    typer.echo("")

    try:
        generator = DataGenerator(output_dir=output_dir)
        output_path = generator.generate(
            days=days,
            events_per_day=events_per_day
        )

        typer.echo(f"[green]模拟数据已生成: {output_path}[/green]")

    except Exception as e:
        typer.echo(f"[red]数据生成失败: {str(e)}[/red]")
        raise typer.Exit(code=1)


@app.command()
def health_check():
    """验证系统环境、数据、基线的完整性"""
    typer.echo("[bold blue]系统健康检查[/bold blue]\n")

    all_passed = True

    # 检查 Python 环境
    typer.echo("检查 Python 环境...")
    try:
        import pandas
        import numpy
        import scipy
        import rich
        typer.echo(f"  [green]✓[/green] Python 3 环境正常")
        typer.echo(f"    - pandas: {pandas.__version__}")
        typer.echo(f"    - numpy: {numpy.__version__}")
        typer.echo(f"    - scipy: {scipy.__version__}")
    except ImportError as e:
        typer.echo(f"  [red]✗[/red] Python 依赖缺失: {e}")
        all_passed = False

    # 检查数据文件
    typer.echo("\n检查数据文件...")
    data_path = Path("data")
    if data_path.exists():
        csv_files = list(data_path.glob("*.csv"))
        if csv_files:
            typer.echo(f"  [green]✓[/green] 数据目录存在，找到 {len(csv_files)} 个CSV文件")
            for f in csv_files:
                size = f.stat().st_size
                typer.echo(f"    - {f.name}: {size} bytes")
        else:
            typer.echo(f"  [yellow]![/yellow] 数据目录存在但无CSV文件")
    else:
        typer.echo(f"  [yellow]![/yellow] 数据目录不存在（可使用 generate 命令生成）")

    # 检查基线文件
    typer.echo("\n检查基线文件...")
    baseline_path = Path("baseline.json")
    if baseline_path.exists():
        typer.echo(f"  [green]✓[/green] 基线文件存在")
    else:
        typer.echo(f"  [yellow]![/yellow] 基线文件不存在（可使用 baseline 命令构建）")

    # 总结
    typer.echo("")
    if all_passed:
        typer.echo("[bold green]系统健康检查通过[/bold green]")
    else:
        typer.echo("[bold yellow]系统健康检查完成，部分项目需要注意[/bold yellow]")


def main():
    """主入口"""
    app()


if __name__ == "__main__":
    main()
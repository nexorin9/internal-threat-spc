"""CLI输出格式化器

将检测结果格式化为Rich彩色CLI输出
"""

from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime

# 兼容导入
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.user_event import AnomalyResult


# 尝试导入Rich库，若失败则使用纯文本
try:
    from rich.console import Console
    from rich.table import Table
    from rich.panel import Panel
    from rich.text import Text
    from rich import print as rprint
    RICH_AVAILABLE = True
except ImportError:
    RICH_AVAILABLE = False
    Console = None
    Table = None
    Panel = None
    Text = None


# 颜色主题
class ColorTheme:
    """颜色主题定义"""
    # ANSI颜色码（兼容不支持Rich的环境）
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"

    # 前景色
    BLACK = "\033[30m"
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    BLUE = "\033[34m"
    MAGENTA = "\033[35m"
    CYAN = "\033[36m"
    WHITE = "\033[37m"

    # 亮色
    BRIGHT_RED = "\033[91m"
    BRIGHT_GREEN = "\033[92m"
    BRIGHT_YELLOW = "\033[93m"
    BRIGHT_BLUE = "\033[94m"
    BRIGHT_MAGENTA = "\033[95m"
    BRIGHT_CYAN = "\033[96m"

    @staticmethod
    def level_color(level: str) -> str:
        """根据异常等级获取颜色

        Args:
            level: 异常等级

        Returns:
            颜色码
        """
        colors = {
            "normal": ColorTheme.GREEN,
            "concern": ColorTheme.YELLOW,
            "warning": ColorTheme.RED,
            "high_risk": ColorTheme.BRIGHT_RED
        }
        return colors.get(level, ColorTheme.RESET)

    @staticmethod
    def level_symbol(level: str) -> str:
        """根据异常等级获取符号

        Args:
            level: 异常等级

        Returns:
            符号
        """
        symbols = {
            "normal": "✓",
            "concern": "~",
            "warning": "!",
            "high_risk": "!!"
        }
        return symbols.get(level, "?")


class OutputFormatter:
    """CLI输出格式化器

    支持Rich彩色输出和纯文本回退
    """

    def __init__(self, use_rich: bool = True):
        """初始化格式化器

        Args:
            use_rich: 是否使用Rich库
        """
        self.use_rich = use_rich and RICH_AVAILABLE
        if self.use_rich:
            self.console = Console()
        else:
            self.console = None

    def _format_level_text(self, level: str, text: str) -> str:
        """格式化带等级颜色的文本（纯文本模式）"""
        color = ColorTheme.level_color(level)
        symbol = ColorTheme.level_symbol(level)
        return f"{color}{symbol} {text}{ColorTheme.RESET}"

    def _format_level_rich(self, level: str, text: str):
        """格式化带等级颜色的文本（Rich模式）"""
        color_map = {
            "normal": "green",
            "concern": "yellow",
            "warning": "red",
            "high_risk": "bright_red"
        }
        style = color_map.get(level, "white")
        return Text(f"● {text}", style=style)

    def _get_anomaly_result(self, r):
        """Extract anomaly result from various object types"""
        if hasattr(r, 'anomaly_result'):
            return r.anomaly_result
        elif isinstance(r, dict):
            return r.get('anomaly_result', {})
        else:
            return {}

    def _get_user_id(self, r):
        """Extract user_id from various object types"""
        if hasattr(r, 'user_id'):
            return r.user_id
        elif isinstance(r, dict):
            return r.get('user_id', '')
        else:
            return ''

    def format_high_risk_users(
        self,
        results: List,
        min_score: float = 75.0
    ) -> str:
        """格式化高危用户表格输出

        Args:
            results: 检测结果列表
            min_score: 最小异常分数阈值

        Returns:
            格式化的字符串
        """
        if not results:
            return "无高危用户报告"

        # 过滤高危用户
        high_risk = []
        for r in results:
            anomaly = self._get_anomaly_result(r)
            score = anomaly.get('anomaly_score', 0) if isinstance(anomaly, dict) else getattr(anomaly, 'anomaly_score', 0)
            if score >= min_score:
                high_risk.append(r)

        if not high_risk:
            return "未检测到高危用户"

        # 排序
        high_risk.sort(
            key=lambda x: self._get_anomaly_score(x),
            reverse=True
        )

        if self.use_rich:
            return self._format_high_risk_rich(high_risk)
        else:
            return self._format_high_risk_text(high_risk)

    def _get_anomaly_score(self, r):
        """Get anomaly score from various object types"""
        anomaly = self._get_anomaly_result(r)
        if isinstance(anomaly, dict):
            return anomaly.get('anomaly_score', 0)
        return getattr(anomaly, 'anomaly_score', 0)

    def _get_anomaly_level(self, r):
        """Get anomaly level from various object types"""
        anomaly = self._get_anomaly_result(r)
        if isinstance(anomaly, dict):
            return anomaly.get('anomaly_level', 'unknown')
        return getattr(anomaly, 'anomaly_level', 'unknown')

    def _get_detected_features(self, r):
        """Get detected features from various object types"""
        anomaly = self._get_anomaly_result(r)
        if isinstance(anomaly, dict):
            return anomaly.get('detected_features', [])
        return getattr(anomaly, 'detected_features', [])

    def _format_high_risk_rich(self, high_risk: List) -> str:
        """使用Rich格式化高危用户表格"""
        table = Table(title="[bold red]高危用户告警[/bold red]")
        table.add_column("用户ID", style="cyan")
        table.add_column("异常分数", justify="right", style="red")
        table.add_column("异常等级", style="yellow")
        table.add_column("异常特征", style="magenta")
        table.add_column("检测时间", style="dim")

        for r in high_risk:
            anomaly = self._get_anomaly_result(r)
            score = self._get_anomaly_score(r)
            level = self._get_anomaly_level(r)
            features = self._get_detected_features(r)
            user_id = self._get_user_id(r)

            if hasattr(r, 'timestamp'):
                timestamp = str(r.timestamp)
            elif isinstance(r, dict):
                timestamp = r.get('timestamp', '')
            else:
                timestamp = ''

            if isinstance(timestamp, str) and len(timestamp) > 19:
                timestamp = timestamp[:19]

            level_color = {
                "normal": "green",
                "concern": "yellow",
                "warning": "red",
                "high_risk": "bright_red"
            }.get(level, "white")

            table.add_row(
                user_id,
                f"[bold red]{score:.1f}[/bold red]",
                f"[{level_color}]{level}[/{level_color}]",
                ", ".join(features) if features else "无",
                str(timestamp)
            )

        # 使用console.print会直接输出，这里返回string
        from io import StringIO
        sio = StringIO()
        temp_console = Console(file=sio, force_terminal=True)
        temp_console.print(table)
        return sio.getvalue()

    def _format_high_risk_text(self, high_risk: List[Dict[str, Any]]) -> str:
        """纯文本格式化高危用户表格"""
        lines = []
        lines.append("=" * 70)
        lines.append(f"{ColorTheme.BOLD}{ColorTheme.BRIGHT_RED}高危用户告警{ColorTheme.RESET}")
        lines.append("=" * 70)
        lines.append(
            f"{'用户ID':<15} {'分数':>8} {'等级':<12} {'异常特征':<25} {'时间'}"
        )
        lines.append("-" * 70)

        for r in high_risk:
            anomaly = r.get("anomaly_result", {})
            score = anomaly.get("anomaly_score", 0)
            level = anomaly.get("anomaly_level", "unknown")
            features = anomaly.get("detected_features", [])
            timestamp = r.get("timestamp", "")

            if isinstance(timestamp, str) and len(timestamp) > 19:
                timestamp = timestamp[:19]

            level_text = self._format_level_text(level, level)
            features_str = ", ".join(features[:2]) if features else "无"
            if len(features_str) > 23:
                features_str = features_str[:20] + "..."

            lines.append(
                f"{r.get('user_id', ''):<15} "
                f"{ColorTheme.BRIGHT_RED}{score:>8.1f}{ColorTheme.RESET} "
                f"{level_text:<30} "
                f"{features_str:<25} {timestamp}"
            )

        lines.append("=" * 70)
        return "\n".join(lines)

    def format_dept_ranking(
        self,
        rankings: List[Tuple[str, float, int]]
    ) -> str:
        """格式化科室风险排名输出

        Args:
            rankings: [(科室ID, 平均异常分数, 高危用户数)]

        Returns:
            格式化的字符串
        """
        if not rankings:
            return "无科室风险数据"

        if self.use_rich:
            return self._format_dept_ranking_rich(rankings)
        else:
            return self._format_dept_ranking_text(rankings)

    def _format_dept_ranking_rich(self, rankings: List[Tuple[str, float, int]]) -> str:
        """使用Rich格式化科室排名"""
        table = Table(title="[bold yellow]科室风险排名[/bold yellow]")
        table.add_column("排名", justify="right", style="dim")
        table.add_column("科室ID", style="cyan")
        table.add_column("平均异常分数", justify="right", style="red")
        table.add_column("高危用户数", justify="right", style="bright_red")
        table.add_column("风险等级", style="yellow")

        for i, (dept_id, avg_score, high_risk_count) in enumerate(rankings[:10], 1):
            # 根据分数确定风险等级
            if avg_score >= 75:
                risk_level = "高危"
                risk_color = "bright_red"
            elif avg_score >= 50:
                risk_level = "警告"
                risk_color = "red"
            elif avg_score >= 25:
                risk_level = "关注"
                risk_color = "yellow"
            else:
                risk_level = "正常"
                risk_color = "green"

            table.add_row(
                f"[dim]{i}[/dim]",
                dept_id,
                f"[red]{avg_score:.1f}[/red]",
                f"[bright_red]{high_risk_count}[/bright_red]",
                f"[{risk_color}]{risk_level}[/{risk_color}]"
            )

        from io import StringIO
        sio = StringIO()
        temp_console = Console(file=sio, force_terminal=True)
        temp_console.print(table)
        return sio.getvalue()

    def _format_dept_ranking_text(self, rankings: List[Tuple[str, float, int]]) -> str:
        """纯文本格式化科室排名"""
        lines = []
        lines.append("=" * 60)
        lines.append(f"{ColorTheme.BOLD}{ColorTheme.YELLOW}科室风险排名{ColorTheme.RESET}")
        lines.append("=" * 60)
        lines.append(f"{'排名':>4} {'科室ID':<12} {'平均分':>10} {'高危数':>8} {'风险等级'}")
        lines.append("-" * 60)

        for i, (dept_id, avg_score, high_risk_count) in enumerate(rankings[:10], 1):
            # 根据分数确定风险等级
            if avg_score >= 75:
                risk_level = self._format_level_text("high_risk", "高危")
            elif avg_score >= 50:
                risk_level = self._format_level_text("warning", "警告")
            elif avg_score >= 25:
                risk_level = self._format_level_text("concern", "关注")
            else:
                risk_level = self._format_level_text("normal", "正常")

            lines.append(
                f"{i:>4} {dept_id:<12} "
                f"{ColorTheme.RED}{avg_score:>10.1f}{ColorTheme.RESET} "
                f"{ColorTheme.BRIGHT_RED}{high_risk_count:>8}{ColorTheme.RESET} "
                f"{risk_level}"
            )

        lines.append("=" * 60)
        return "\n".join(lines)

    def format_trend_summary(
        self,
        user_trends: Dict[str, str],
        high_risk_users: List[str]
    ) -> str:
        """格式化异常趋势摘要

        Args:
            user_trends: {user_id: trend} 用户趋势字典
            high_risk_users: 高危用户ID列表

        Returns:
            格式化的字符串
        """
        if not user_trends:
            return "无趋势数据"

        if self.use_rich:
            return self._format_trend_summary_rich(user_trends, high_risk_users)
        else:
            return self._format_trend_summary_text(user_trends, high_risk_users)

    def _format_trend_summary_rich(
        self,
        user_trends: Dict[str, str],
        high_risk_users: List[str]
    ) -> str:
        """使用Rich格式化趋势摘要"""
        panel = Panel(
            "[bold]异常趋势摘要[/bold]\n\n" +
            "\n".join([
                f"[cyan]{user_id}[/cyan]: [yellow]{trend}[/yellow]"
                for user_id, trend in user_trends.items()
            ]),
            title="趋势报告",
            border_style="blue"
        )

        from io import StringIO
        sio = StringIO()
        temp_console = Console(file=sio, force_terminal=True)
        temp_console.print(panel)
        return sio.getvalue()

    def _format_trend_summary_text(
        self,
        user_trends: Dict[str, str],
        high_risk_users: List[str]
    ) -> str:
        """纯文本格式化趋势摘要"""
        lines = []
        lines.append("=" * 50)
        lines.append(f"{ColorTheme.BOLD}异常趋势摘要{ColorTheme.RESET}")
        lines.append("=" * 50)

        trend_colors = {
            "上升": ColorTheme.RED,
            "下降": ColorTheme.GREEN,
            "稳定": ColorTheme.YELLOW,
            "无数据": ColorTheme.DIM
        }

        for user_id, trend in user_trends.items():
            color = trend_colors.get(trend, ColorTheme.RESET)
            marker = "⚠" if user_id in high_risk_users else " "
            lines.append(
                f"{marker} {user_id:<15} {color}{trend}{ColorTheme.RESET}"
            )

        lines.append("=" * 50)
        return "\n".join(lines)

    def format_statistics(self, stats: Dict[str, Any]) -> str:
        """格式化统计信息

        Args:
            stats: 统计信息字典

        Returns:
            格式化的字符串
        """
        if self.use_rich:
            return self._format_statistics_rich(stats)
        else:
            return self._format_statistics_text(stats)

    def print_high_risk_users(self, results: List, min_score: float = 75.0) -> None:
        """打印高危用户表格

        Args:
            results: 检测结果列表
            min_score: 最小异常分数阈值
        """
        output = self.format_high_risk_users(results, min_score)
        if self.use_rich:
            self.console.print(output)
        else:
            print(output)

    def print_all_users_table(self, results: List) -> None:
        """打印所有用户表格

        Args:
            results: 检测结果列表
        """
        if not results:
            print("无用户数据")
            return

        if self.use_rich:
            table = Table(title="[bold]所有用户检测结果[/bold]")
            table.add_column("用户ID", style="cyan")
            table.add_column("异常分数", justify="right", style="red")
            table.add_column("异常等级", style="yellow")
            table.add_column("异常特征", style="magenta")

            for r in results:
                if hasattr(r, 'anomaly_result'):
                    user_id = r.anomaly_result.user_id
                    score = r.anomaly_result.anomaly_score
                    level = r.anomaly_result.anomaly_level
                    features = r.anomaly_result.detected_features
                else:
                    user_id = r.get('user_id', '')
                    anomaly = r.get('anomaly_result', {})
                    score = anomaly.get('anomaly_score', 0)
                    level = anomaly.get('anomaly_level', 'unknown')
                    features = anomaly.get('detected_features', [])

                level_color = {"normal": "green", "concern": "yellow",
                               "warning": "red", "high_risk": "bright_red"}.get(level, "white")

                table.add_row(
                    user_id,
                    f"{score:.1f}",
                    f"[{level_color}]{level}[/{level_color}]",
                    ", ".join(features) if features else "无"
                )
            self.console.print(table)
        else:
            print("=" * 70)
            print(f"{'用户ID':<15} {'分数':>8} {'等级':<12} {'异常特征'}")
            print("-" * 70)
            for r in results:
                if hasattr(r, 'anomaly_result'):
                    user_id = r.anomaly_result.user_id
                    score = r.anomaly_result.anomaly_score
                    level = r.anomaly_result.anomaly_level
                    features = r.anomaly_result.detected_features
                else:
                    user_id = r.get('user_id', '')
                    anomaly = r.get('anomaly_result', {})
                    score = anomaly.get('anomaly_score', 0)
                    level = anomaly.get('anomaly_level', 'unknown')
                    features = anomaly.get('detected_features', [])
                level_text = self._format_level_text(level, level)
                features_str = ", ".join(features[:2]) if features else "无"
                print(f"{user_id:<15} {score:>8.1f} {level_text:<20} {features_str}")
            print("=" * 70)

    def print_summary(self, results: List) -> None:
        """打印统计摘要

        Args:
            results: 检测结果列表
        """
        # 计算统计
        total = len(results)
        high_risk = warning = concern = normal = 0
        scores = []

        for r in results:
            if hasattr(r, 'anomaly_result'):
                score = r.anomaly_result.anomaly_score
                level = r.anomaly_result.anomaly_level
            else:
                anomaly = r.get('anomaly_result', {})
                score = anomaly.get('anomaly_score', 0)
                level = anomaly.get('anomaly_level', 'unknown')

            scores.append(score)
            if level == "high_risk":
                high_risk += 1
            elif level == "warning":
                warning += 1
            elif level == "concern":
                concern += 1
            else:
                normal += 1

        avg_score = sum(scores) / total if scores else 0

        stats = {
            "total_users": total,
            "high_risk_count": high_risk,
            "warning_count": warning,
            "concern_count": concern,
            "normal_count": normal,
            "avg_score": avg_score
        }

        output = self.format_statistics(stats)
        if self.use_rich:
            self.console.print(output)
        else:
            print(output)

    def print_user_detail(self, result) -> None:
        """打印用户详情

        Args:
            result: DetectionResult对象
        """
        if hasattr(result, 'anomaly_result'):
            user_id = result.anomaly_result.user_id
            score = result.anomaly_result.anomaly_score
            level = result.anomaly_result.anomaly_level
            features = result.anomaly_result.detected_features
            details = result.anomaly_result.details
            features_dict = result.features
        else:
            user_id = result.get('user_id', '')
            anomaly = result.get('anomaly_result', {})
            score = anomaly.get('anomaly_score', 0)
            level = anomaly.get('anomaly_level', 'unknown')
            features = anomaly.get('detected_features', [])
            details = anomaly.get('details', '')
            features_dict = result.get('features', {})

        if self.use_rich:
            panel = Panel(
                f"[bold cyan]用户ID:[/bold cyan] {user_id}\n"
                f"[bold red]异常分数:[/bold red] {score:.1f}\n"
                f"[bold yellow]异常等级:[/bold yellow] {level}\n"
                f"[bold magenta]异常特征:[/bold magenta] {', '.join(features) if features else '无'}\n"
                f"[bold]详细信息:[/bold] {details}",
                title="用户异常详情",
                border_style="red"
            )
            self.console.print(panel)
        else:
            print("=" * 50)
            print(f"{'用户ID':<10}: {user_id}")
            print(f"{'异常分数':<10}: {score:.1f}")
            print(f"{'异常等级':<10}: {level}")
            print(f"{'异常特征':<10}: {', '.join(features) if features else '无'}")
            print(f"{'详细信息':<10}: {details}")
            print("=" * 50)

    def save_report(self, results: List, filepath: str) -> bool:
        """保存报告到文件

        Args:
            results: 检测结果列表
            filepath: 文件路径

        Returns:
            是否成功
        """
        try:
            import json
            from datetime import datetime

            data = []
            for r in results:
                if hasattr(r, 'anomaly_result'):
                    data.append({
                        "user_id": r.anomaly_result.user_id,
                        "anomaly_score": r.anomaly_result.anomaly_score,
                        "anomaly_level": r.anomaly_result.anomaly_level,
                        "detected_features": r.anomaly_result.detected_features,
                        "details": r.anomaly_result.details
                    })
                else:
                    anomaly = r.get('anomaly_result', {})
                    data.append({
                        "user_id": r.get('user_id', ''),
                        "anomaly_score": anomaly.get('anomaly_score', 0),
                        "anomaly_level": anomaly.get('anomaly_level', 'unknown'),
                        "detected_features": anomaly.get('detected_features', []),
                        "details": anomaly.get('details', '')
                    })

            output = {
                "timestamp": datetime.now().isoformat(),
                "total_users": len(data),
                "results": data
            }

            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(output, f, ensure_ascii=False, indent=2)
            return True
        except Exception as e:
            print(f"保存报告失败: {e}")
            return False

    def _format_statistics_rich(self, stats: Dict[str, Any]) -> str:
        """使用Rich格式化统计信息"""
        total = stats.get("total_users", 0)
        high_risk = stats.get("high_risk_count", 0)
        warning = stats.get("warning_count", 0)
        concern = stats.get("concern_count", 0)
        normal = stats.get("normal_count", 0)
        avg_score = stats.get("avg_score", 0.0)

        panel = Panel(
            f"[bold]总用户数:[/bold] [cyan]{total}[/cyan]\n"
            f"[bold red]高危用户:[/bold red] [red]{high_risk}[/red]\n"
            f"[bold red]警告用户:[/bold red] [red]{warning}[/red]\n"
            f"[bold yellow]关注用户:[/bold yellow] [yellow]{concern}[/yellow]\n"
            f"[bold green]正常用户:[/bold green] [green]{normal}[/green]\n"
            f"[bold]平均分数:[/bold] [cyan]{avg_score:.1f}[/cyan]",
            title="检测统计",
            border_style="green"
        )

        from io import StringIO
        sio = StringIO()
        temp_console = Console(file=sio, force_terminal=True)
        temp_console.print(panel)
        return sio.getvalue()

    def _format_statistics_text(self, stats: Dict[str, Any]) -> str:
        """纯文本格式化统计信息"""
        lines = []
        lines.append("=" * 40)
        lines.append(f"{ColorTheme.BOLD}检测统计报告{ColorTheme.RESET}")
        lines.append("=" * 40)

        total = stats.get("total_users", 0)
        lines.append(f"  总用户数: {ColorTheme.CYAN}{total}{ColorTheme.RESET}")
        lines.append(
            f"  高危用户: {ColorTheme.BRIGHT_RED}{stats.get('high_risk_count', 0)}{ColorTheme.RESET}"
        )
        lines.append(
            f"  警告用户: {ColorTheme.RED}{stats.get('warning_count', 0)}{ColorTheme.RESET}"
        )
        lines.append(
            f"  关注用户: {ColorTheme.YELLOW}{stats.get('concern_count', 0)}{ColorTheme.RESET}"
        )
        lines.append(
            f"  正常用户: {ColorTheme.GREEN}{stats.get('normal_count', 0)}{ColorTheme.RESET}"
        )
        lines.append(
            f"  平均分数: {ColorTheme.CYAN}{stats.get('avg_score', 0.0):.1f}{ColorTheme.RESET}"
        )

        lines.append("=" * 40)
        return "\n".join(lines)

    def format_banner(self, title: str) -> str:
        """格式化横幅

        Args:
            title: 标题

        Returns:
            格式化的字符串
        """
        if self.use_rich:
            panel = Panel(
                f"[bold cyan]{title}[/bold cyan]",
                border_style="cyan",
                box=box.DOUBLE
            )
            from io import StringIO
            sio = StringIO()
            temp_console = Console(file=sio, force_terminal=True)
            temp_console.print(panel)
            return sio.getvalue()
        else:
            width = 60
            lines = []
            lines.append("=" * width)
            lines.append(f"{ColorTheme.BOLD}{ColorTheme.CYAN}{title.center(width)}{ColorTheme.RESET}")
            lines.append("=" * width)
            return "\n".join(lines)


# 全局格式化器实例
_default_formatter: Optional[OutputFormatter] = None


def get_formatter(use_rich: bool = True) -> OutputFormatter:
    """获取全局格式化器实例

    Args:
        use_rich: 是否使用Rich

    Returns:
        OutputFormatter实例
    """
    global _default_formatter
    if _default_formatter is None:
        _default_formatter = OutputFormatter(use_rich=use_rich)
    return _default_formatter


# 便捷函数
def format_high_risk_table(results: List[Dict[str, Any]], min_score: float = 75.0) -> str:
    """格式化高危用户表格的便捷函数"""
    return get_formatter().format_high_risk_users(results, min_score)


def format_dept_risk_table(rankings: List[Tuple[str, float, int]]) -> str:
    """格式化科室风险排名的便捷函数"""
    return get_formatter().format_dept_ranking(rankings)


def format_trend(user_trends: Dict[str, str], high_risk_users: List[str]) -> str:
    """格式化异常趋势摘要的便捷函数"""
    return get_formatter().format_trend_summary(user_trends, high_risk_users)


def format_stats(stats: Dict[str, Any]) -> str:
    """格式化统计信息的便捷函数"""
    return get_formatter().format_statistics(stats)


# 尝试导入box用于Rich
try:
    from rich.box import DOUBLE as box
except ImportError:
    box = None


if __name__ == "__main__":
    print("=" * 60)
    print("CLI输出格式化器 - 测试验证")
    print("=" * 60)

    formatter = OutputFormatter(use_rich=False)

    # 测试高危用户表格
    print("\n测试高危用户表格:")
    test_results = [
        {
            "user_id": "user_001",
            "anomaly_result": {
                "anomaly_score": 92.5,
                "anomaly_level": "high_risk",
                "detected_features": ["access_frequency", "work_hours_ratio"],
                "timestamp": "2026-05-21T10:30:00"
            },
            "timestamp": "2026-05-21T10:30:00"
        },
        {
            "user_id": "user_015",
            "anomaly_result": {
                "anomaly_score": 78.3,
                "anomaly_level": "high_risk",
                "detected_features": ["dept_dispersion"],
                "timestamp": "2026-05-21T10:30:00"
            },
            "timestamp": "2026-05-21T10:30:00"
        }
    ]
    print(formatter.format_high_risk_users(test_results))

    # 测试科室排名
    print("\n测试科室风险排名:")
    test_rankings = [
        ("DEPT_003", 82.5, 3),
        ("DEPT_007", 75.2, 2),
        ("DEPT_001", 58.1, 1),
        ("DEPT_005", 35.0, 0),
        ("DEPT_002", 18.5, 0)
    ]
    print(formatter.format_dept_ranking(test_rankings))

    # 测试统计信息
    print("\n测试统计信息:")
    test_stats = {
        "total_users": 10,
        "high_risk_count": 2,
        "warning_count": 3,
        "concern_count": 2,
        "normal_count": 3,
        "avg_score": 45.6
    }
    print(formatter.format_statistics(test_stats))

    # 测试趋势摘要
    print("\n测试趋势摘要:")
    test_trends = {
        "user_001": "上升",
        "user_015": "稳定",
        "user_003": "下降"
    }
    print(formatter.format_trend_summary(test_trends, ["user_001"]))

    print("\n测试通过！")
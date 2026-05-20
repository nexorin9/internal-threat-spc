"""行为特征提取器

从UserEvent序列中提取多维特征：
- 访问频率
- 作息偏离度（工作时间段占比）
- 科室分散度
- 权限使用率
"""

from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Tuple
from collections import defaultdict
import sys

# 兼容相对导入和直接运行
if __name__.startswith("src.") or ".".join(sys.path[0].split("/")[-2:]) == "internal-threat-spc/src":
    from ..models.user_event import UserEvent, BehaviorBaseline
else:
    from models.user_event import UserEvent, BehaviorBaseline


# 工作时间定义（默认 8:00-18:00）
DEFAULT_WORK_START = 8
DEFAULT_WORK_END = 18


class FeatureExtractor:
    """行为特征提取器

    从用户事件序列中提取多维行为特征
    """

    def __init__(
        self,
        work_start: int = DEFAULT_WORK_START,
        work_end: int = DEFAULT_WORK_END
    ):
        """初始化特征提取器

        Args:
            work_start: 工作开始时间（小时）
            work_end: 工作结束时间（小时）
        """
        self.work_start = work_start
        self.work_end = work_end

    def is_work_hours(self, hour: int) -> bool:
        """判断是否在工作时间内"""
        return self.work_start <= hour < self.work_end

    def extract_single(
        self,
        user_id: str,
        events: List[UserEvent]
    ) -> Dict[str, float]:
        """提取单个用户的多维特征

        Args:
            user_id: 用户ID
            events: 该用户的事件列表

        Returns:
            特征字典
        """
        if not events:
            return {
                "user_id": user_id,
                "access_frequency": 0.0,
                "work_hours_ratio": 0.0,
                "dept_dispersion": 0.0,
                "auth_usage_rate": 1.0,
                "off_hours_count": 0,
                "unauthorized_count": 0,
                "dept_count": 0,
                "event_count": 0
            }

        # 按时间排序
        sorted_events = sorted(events, key=lambda e: e.timestamp)

        # 1. 访问频率（每天事件数）
        access_frequency = self._extract_access_frequency(sorted_events)

        # 2. 作息偏离度（工作时间段占比）
        work_hours_ratio = self._extract_work_hours_ratio(sorted_events)

        # 3. 科室分散度
        dept_dispersion = self._extract_dept_dispersion(sorted_events)

        # 4. 权限使用率
        auth_usage_rate = self._extract_auth_usage_rate(sorted_events)

        # 额外统计
        off_hours_count = sum(1 for e in sorted_events if not self.is_work_hours(e.timestamp.hour))
        unauthorized_count = sum(1 for e in sorted_events if not e.is_authorized)
        dept_count = len(set(e.dept_accessed for e in sorted_events))

        return {
            "user_id": user_id,
            "access_frequency": access_frequency,
            "work_hours_ratio": work_hours_ratio,
            "dept_dispersion": dept_dispersion,
            "auth_usage_rate": auth_usage_rate,
            "off_hours_count": off_hours_count,
            "unauthorized_count": unauthorized_count,
            "dept_count": dept_count,
            "event_count": len(sorted_events)
        }

    def _extract_access_frequency(self, events: List[UserEvent]) -> float:
        """提取访问频率特征

        计算每天平均事件数（如果有多个事件）

        Args:
            events: 已排序的事件列表

        Returns:
            每天平均事件数
        """
        if len(events) < 2:
            return float(len(events))

        # 计算时间跨度（天）
        time_span = (events[-1].timestamp - events[0].timestamp).total_seconds() / 86400
        days = max(1.0, time_span)

        return len(events) / days

    def _extract_work_hours_ratio(self, events: List[UserEvent]) -> float:
        """提取作息偏离度（工作时间段占比）

        工作时间内事件占比，越低说明越偏离正常作息

        Args:
            events: 事件列表

        Returns:
            工作时间内事件占比（0-1）
        """
        if not events:
            return 1.0

        work_hours_count = sum(
            1 for e in events
            if self.is_work_hours(e.timestamp.hour)
        )

        return work_hours_count / len(events)

    def _extract_dept_dispersion(self, events: List[UserEvent]) -> float:
        """提取科室分散度特征

        使用访问不同科室数量衡量，标准化到合理范围

        Args:
            events: 事件列表

        Returns:
            科室分散度指数
        """
        if not events:
            return 0.0

        unique_depts = set(e.dept_accessed for e in events)
        dept_count = len(unique_depts)

        # 使用对数标准化，避免科室数过多时线性增长
        # 假设正常用户访问 1-5 个科室，10+ 为异常分散
        if dept_count <= 1:
            return 0.0
        elif dept_count <= 5:
            return 0.3
        elif dept_count <= 10:
            return 0.7
        else:
            return 1.0

    def _extract_auth_usage_rate(self, events: List[UserEvent]) -> float:
        """提取权限使用率

        已授权事件占比，越低说明越有越权行为

        Args:
            events: 事件列表

        Returns:
            授权事件占比（0-1）
        """
        if not events:
            return 1.0

        authorized_count = sum(1 for e in events if e.is_authorized)

        return authorized_count / len(events)

    def extract_batch(
        self,
        user_events: Dict[str, List[UserEvent]]
    ) -> Dict[str, Dict[str, float]]:
        """批量提取多个用户的特征

        Args:
            user_events: 用户ID到事件列表的映射

        Returns:
            用户ID到特征字典的映射
        """
        results = {}
        for user_id, events in user_events.items():
            results[user_id] = self.extract_single(user_id, events)

        return results

    def extract_from_dataframe(self, df) -> Dict[str, Dict[str, float]]:
        """从DataFrame提取特征

        假设DataFrame包含以下列：
        user_id, timestamp, dept_accessed, is_authorized, system, action_type

        Args:
            df: pandas DataFrame

        Returns:
            用户ID到特征字典的映射
        """
        if df.empty:
            return {}

        # 按用户分组
        user_groups = df.groupby("user_id")

        results = {}
        for user_id, group in user_groups:
            # 将DataFrame行转换回UserEvent列表
            events = []
            for _, row in group.iterrows():
                event = UserEvent(
                    user_id=row["user_id"],
                    timestamp=row["timestamp"],
                    system=row.get("system", "unknown"),
                    dept_accessed=row["dept_accessed"],
                    action_type=row.get("action_type", "query"),
                    duration_seconds=int(row.get("duration_seconds", 0)),
                    is_authorized=row.get("is_authorized", True)
                )
                events.append(event)

            results[user_id] = self.extract_single(user_id, events)

        return results


class FeatureStatistics:
    """特征统计量计算器

    计算特征的均值、标准差等统计量，用于基线建立
    """

    @staticmethod
    def compute_statistics(features: List[Dict[str, float]]) -> Dict[str, Dict[str, float]]:
        """计算特征的统计量

        Args:
            features: 特征字典列表

        Returns:
            每个特征的统计量字典
        """
        if not features:
            return {}

        # 需要统计的特征列
        feature_keys = [
            "access_frequency",
            "work_hours_ratio",
            "dept_dispersion",
            "auth_usage_rate"
        ]

        stats = {}
        for key in feature_keys:
            values = [f.get(key, 0.0) for f in features if key in f]
            if not values:
                continue

            mean_val = sum(values) / len(values)
            variance = sum((v - mean_val) ** 2 for v in values) / len(values)
            std_val = variance ** 0.5

            stats[key] = {
                "mean": mean_val,
                "std": std_val,
                "min": min(values),
                "max": max(values),
                "count": len(values)
            }

        return stats

    @staticmethod
    def compute_user_baselines(
        features: Dict[str, Dict[str, float]],
        ewma_lambda: float = 0.3
    ) -> Dict[str, List[BehaviorBaseline]]:
        """为每个用户计算各特征的EWMA基线

        Args:
            features: 用户特征字典
            ewma_lambda: EWMA平滑系数

        Returns:
            用户ID到基线列表的映射
        """
        baselines = {}

        for user_id, user_features in features.items():
            user_baselines = []

            # 访问频率基线
            if user_features["event_count"] > 0:
                freq_baseline = BehaviorBaseline(
                    user_id=user_id,
                    feature_name="access_frequency",
                    ewma_lambda=ewma_lambda,
                    center_line=user_features["access_frequency"]
                )
                freq_baseline.calculate_control_limits()
                user_baselines.append(freq_baseline)

            # 作息偏离度基线（工作时间段占比，越高越正常）
            work_ratio_baseline = BehaviorBaseline(
                user_id=user_id,
                feature_name="work_hours_ratio",
                ewma_lambda=ewma_lambda,
                center_line=user_features["work_hours_ratio"]
            )
            work_ratio_baseline.calculate_control_limits()
            user_baselines.append(work_ratio_baseline)

            # 科室分散度基线（越低越正常）
            dept_baseline = BehaviorBaseline(
                user_id=user_id,
                feature_name="dept_dispersion",
                ewma_lambda=ewma_lambda,
                center_line=user_features["dept_dispersion"]
            )
            dept_baseline.calculate_control_limits()
            user_baselines.append(dept_baseline)

            # 权限使用率基线（越高越正常）
            auth_baseline = BehaviorBaseline(
                user_id=user_id,
                feature_name="auth_usage_rate",
                ewma_lambda=ewma_lambda,
                center_line=user_features["auth_usage_rate"]
            )
            auth_baseline.calculate_control_limits()
            user_baselines.append(auth_baseline)

            baselines[user_id] = user_baselines

        return baselines


def extract_features_from_csv(csv_path: str) -> Dict[str, Dict[str, float]]:
    """从CSV文件提取特征的便捷函数

    Args:
        csv_path: CSV文件路径

    Returns:
        用户特征字典
    """
    # 延迟导入避免循环依赖
    if __name__.startswith("src.") or ".".join(sys.path[0].split("/")[-2:]) == "internal-threat-spc/src":
        from ..data.loader import CSVDataLoader, DataFrameBuilder
    else:
        from data.loader import CSVDataLoader, DataFrameBuilder

    loader = CSVDataLoader(csv_path)
    events = loader.load()

    # 按用户分组
    user_events: Dict[str, List[UserEvent]] = defaultdict(list)
    for event in events:
        user_events[event.user_id].append(event)

    # 提取特征
    extractor = FeatureExtractor()
    return extractor.extract_batch(user_events)
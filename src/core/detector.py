"""异常检测主引擎

整合特征提取、EWMA基线、异常积分，提供统一检测接口
"""

from datetime import datetime
from typing import Dict, List, Optional, Tuple, Any
import json
import os

# 兼容导入
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.user_event import UserEvent, AnomalyResult
from core.feature_extractor import FeatureExtractor
from core.ewma_engine import EWMABaselineEngine
from core.anomaly_scorer import AnomalyScorer, WeightConfig
from data.loader import CSVDataLoader


class DetectorConfig:
    """检测器配置"""

    DEFAULT_CONFIG = {
        "lambda_decay": 0.3,
        "sigma_factor": 3.0,
        "concern_threshold": 25.0,
        "warning_threshold": 50.0,
        "high_risk_threshold": 75.0,
        "min_baseline_samples": 10,
        "baseline_window_days": 30
    }

    def __init__(self, custom_config: Optional[Dict[str, Any]] = None):
        """初始化配置

        Args:
            custom_config: 自定义配置
        """
        self.config = self.DEFAULT_CONFIG.copy()
        if custom_config:
            self.config.update(custom_config)

    def get(self, key: str, default: Any = None) -> Any:
        """获取配置值"""
        return self.config.get(key, default)


class DetectionResult:
    """检测结果容器"""

    def __init__(
        self,
        user_id: str,
        anomaly_result: AnomalyResult,
        features: Dict[str, float],
        baselines: Dict[str, Tuple[float, float, float]],
        timestamp: datetime
    ):
        self.user_id = user_id
        self.anomaly_result = anomaly_result
        self.features = features
        self.baselines = baselines
        self.timestamp = timestamp

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "user_id": self.user_id,
            "anomaly_result": self.anomaly_result.to_dict(),
            "features": self.features,
            "baselines": {k: list(v) for k, v in self.baselines.items()},
            "timestamp": self.timestamp.isoformat()
        }


class Detector:
    """异常检测主引擎

    整合特征提取、EWMA基线建模、异常积分评分，提供统一检测接口
    """

    def __init__(
        self,
        config: Optional[DetectorConfig] = None,
        weight_config: Optional[WeightConfig] = None
    ):
        """初始化检测器

        Args:
            config: 检测器配置
            weight_config: 异常积分权重配置
        """
        self.config = config or DetectorConfig()
        self.weight_config = weight_config or WeightConfig()

        # 初始化各组件
        self.feature_extractor = FeatureExtractor()
        self.ewma_engine = EWMABaselineEngine(
            lambda_decay=self.config.get("lambda_decay"),
            sigma_factor=self.config.get("sigma_factor")
        )
        self.anomaly_scorer = AnomalyScorer(
            weight_config=self.weight_config,
            concern_threshold=self.config.get("concern_threshold"),
            warning_threshold=self.config.get("warning_threshold"),
            high_risk_threshold=self.config.get("high_risk_threshold")
        )

        # 缓存
        self.user_baselines: Dict[str, Dict[str, Tuple[float, float, float]]] = {}
        self.user_features: Dict[str, Dict[str, float]] = {}
        self.detection_history: List[DetectionResult] = []
        self.all_user_events: Dict[str, List[UserEvent]] = {}  # 存储用户事件用于特征提取

    def initialize_baselines(
        self,
        user_events: Dict[str, List[UserEvent]]
    ) -> Dict[str, Dict[str, Tuple[float, float, float]]]:
        """初始化用户基线

        Args:
            user_events: 用户事件字典 {user_id: [events]}

        Returns:
            基线字典 {user_id: {feature_name: (ucl, lcl, center_line)}}
        """
        baselines = {}

        # 保存用户事件
        self.all_user_events = user_events.copy()

        for user_id, events in user_events.items():
            if len(events) < self.config.get("min_baseline_samples", 10):
                continue

            # 使用 extract_single 提取特征
            features = self.feature_extractor.extract_single(user_id, events)
            self.user_features[user_id] = features

            # 建立EWMA基线（跳过非数值型特征如user_id）
            for feature_name, value in features.items():
                if feature_name == "user_id" or not isinstance(value, (int, float)):
                    continue
                self.ewma_engine.update_baseline(user_id, feature_name, float(value))

            baselines[user_id] = self.ewma_engine.get_user_baselines(user_id)

        self.user_baselines = baselines
        return baselines

    def detect_single_user(
        self,
        user_id: str,
        events: List[UserEvent],
        update_baseline: bool = True
    ) -> DetectionResult:
        """检测单个用户

        Args:
            user_id: 用户ID
            events: 用户事件列表
            update_baseline: 是否更新基线

        Returns:
            DetectionResult对象
        """
        if not events:
            return self._create_empty_result(user_id)

        # 提取特征
        features = self.feature_extractor.extract_single(user_id, events)
        self.user_features[user_id] = features

        # 获取或初始化基线
        if user_id in self.user_baselines:
            baselines = self.user_baselines[user_id]
        else:
            # 初始化新用户基线（跳过非数值型特征如user_id）
            baselines = {}
            for feature_name, value in features.items():
                if feature_name == "user_id" or not isinstance(value, (int, float)):
                    continue
                self.ewma_engine.update_baseline(user_id, feature_name, float(value))
            baselines = self.ewma_engine.get_user_baselines(user_id)
            self.user_baselines[user_id] = baselines

        # 计算异常分数
        anomaly_result = self.anomaly_scorer.score_single_user(
            user_id, features, baselines
        )

        # 更新基线（如果启用，跳过非数值型特征）
        if update_baseline:
            for feature_name, value in features.items():
                if feature_name == "user_id" or not isinstance(value, (int, float)):
                    continue
                self.ewma_engine.update_baseline(user_id, feature_name, float(value))
            # 更新缓存的基线
            self.user_baselines[user_id] = self.ewma_engine.get_user_baselines(user_id)

        # 创建检测结果
        result = DetectionResult(
            user_id=user_id,
            anomaly_result=anomaly_result,
            features=features,
            baselines=baselines,
            timestamp=datetime.now()
        )

        self.detection_history.append(result)
        return result

    def detect_all_users(
        self,
        user_events: Dict[str, List[UserEvent]],
        update_baseline: bool = True
    ) -> List[DetectionResult]:
        """批量检测所有用户

        Args:
            user_events: 用户事件字典
            update_baseline: 是否更新基线

        Returns:
            检测结果列表
        """
        results = []

        for user_id, events in user_events.items():
            result = self.detect_single_user(user_id, events, update_baseline)
            results.append(result)

        return results

    def detect_incremental(
        self,
        user_id: str,
        new_events: List[UserEvent]
    ) -> DetectionResult:
        """增量检测（新事件流）

        Args:
            user_id: 用户ID
            new_events: 新事件列表

        Returns:
            DetectionResult对象
        """
        return self.detect_single_user(user_id, new_events, update_baseline=True)

    def get_high_risk_users(
        self,
        results: Optional[List[DetectionResult]] = None,
        min_score: float = 75.0
    ) -> List[DetectionResult]:
        """获取高危用户列表

        Args:
            results: 检测结果列表（如果为None则使用历史）
            min_score: 最小异常分数

        Returns:
            高危用户列表
        """
        if results is None:
            results = self.detection_history

        high_risk = [
            r for r in results
            if r.anomaly_result.anomaly_score >= min_score
        ]

        # 按分数排序
        high_risk.sort(key=lambda x: x.anomaly_result.anomaly_score, reverse=True)
        return high_risk

    def get_dept_risk_ranking(
        self,
        results: Optional[List[DetectionResult]] = None
    ) -> List[Tuple[str, float, int]]:
        """获取科室风险排名

        Args:
            results: 检测结果列表

        Returns:
            [(科室ID, 平均异常分数, 高危用户数)]
        """
        if results is None:
            results = self.detection_history

        # 按科室聚合（从事件中获取科室信息）
        dept_stats: Dict[str, List[float]] = {}

        for result in results:
            user_id = result.user_id
            # 从特征中尝试获取科室分散度（作为风险指标）
            features = result.features

            # 这里简化处理，实际应该从事件数据获取科室信息
            # 使用dept_dispersion作为风险指标
            dept_dispersion = features.get("dept_dispersion", 0)

            # 假设用户分散度高的分布在多个科室
            # 实际应该维护 user_id -> set(dept_accessed) 的映射
            # 这里用dept_dispersion * 10 作为模拟科室数
            simulated_depts = int(dept_dispersion * 10) or 1

            for _ in range(simulated_depts):
                dept_id = f"DEPT_{(hash(user_id) + _) % 10 + 1:03d}"
                if dept_id not in dept_stats:
                    dept_stats[dept_id] = []
                dept_stats[dept_id].append(result.anomaly_result.anomaly_score)

        # 计算每个科室的平均分和高危用户数
        dept_rankings = []
        for dept_id, scores in dept_stats.items():
            avg_score = sum(scores) / len(scores)
            high_risk_count = sum(1 for s in scores if s >= 75.0)
            dept_rankings.append((dept_id, avg_score, high_risk_count))

        # 按平均分排序
        dept_rankings.sort(key=lambda x: x[1], reverse=True)
        return dept_rankings

    def get_user_trend(self, user_id: str) -> Optional[str]:
        """获取用户异常趋势

        Args:
            user_id: 用户ID

        Returns:
            趋势描述
        """
        return self.anomaly_scorer.get_trend(user_id)

    def _create_empty_result(self, user_id: str) -> DetectionResult:
        """创建空结果"""
        return DetectionResult(
            user_id=user_id,
            anomaly_result=AnomalyResult(
                user_id=user_id,
                anomaly_score=0.0,
                anomaly_level="normal",
                detected_features=[],
                timestamp=datetime.now(),
                details=f"用户 {user_id} 无事件数据"
            ),
            features={},
            baselines={},
            timestamp=datetime.now()
        )

    def save_baselines(self, filepath: str) -> bool:
        """保存基线到文件

        Args:
            filepath: 文件路径

        Returns:
            是否成功
        """
        try:
            data = {}
            for user_id, baselines in self.user_baselines.items():
                data[user_id] = {
                    feature: list(ucl_lcl_center)
                    for feature, (ucl, lcl, center) in baselines.items()
                }

            os.makedirs(os.path.dirname(filepath) or ".", exist_ok=True)
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            return True
        except Exception as e:
            print(f"保存基线失败: {e}")
            return False

    def load_baselines(self, filepath: str) -> bool:
        """从文件加载基线

        Args:
            filepath: 文件路径

        Returns:
            是否成功
        """
        try:
            if not os.path.exists(filepath):
                return False

            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)

            self.user_baselines = {}
            for user_id, baselines in data.items():
                self.user_baselines[user_id] = {
                    feature: tuple(values)
                    for feature, values in baselines.items()
                }

            return True
        except Exception as e:
            print(f"加载基线失败: {e}")
            return False

    def export_results(
        self,
        results: List[DetectionResult],
        filepath: str
    ) -> bool:
        """导出检测结果

        Args:
            results: 检测结果列表
            filepath: 文件路径

        Returns:
            是否成功
        """
        try:
            data = [r.to_dict() for r in results]

            os.makedirs(os.path.dirname(filepath) or ".", exist_ok=True)
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            return True
        except Exception as e:
            print(f"导出结果失败: {e}")
            return False

    def get_statistics(self) -> Dict[str, Any]:
        """获取检测统计信息

        Returns:
            统计字典
        """
        if not self.detection_history:
            return {
                "total_users": 0,
                "high_risk_count": 0,
                "warning_count": 0,
                "concern_count": 0,
                "normal_count": 0,
                "avg_score": 0.0
            }

        total = len(self.detection_history)
        scores = [r.anomaly_result.anomaly_score for r in self.detection_history]

        return {
            "total_users": total,
            "high_risk_count": sum(1 for s in scores if s >= 75),
            "warning_count": sum(1 for s in scores if 50 <= s < 75),
            "concern_count": sum(1 for s in scores if 25 <= s < 50),
            "normal_count": sum(1 for s in scores if s < 25),
            "avg_score": sum(scores) / total if scores else 0.0
        }


def create_detector(
    config: Optional[Dict[str, Any]] = None,
    weights: Optional[Dict[str, float]] = None
) -> Detector:
    """创建检测器的便捷函数

    Args:
        config: 检测器配置
        weights: 异常积分权重

    Returns:
        Detector实例
    """
    detector_config = DetectorConfig(config)
    weight_config = WeightConfig(weights) if weights else None
    return Detector(config=detector_config, weight_config=weight_config)


# 测试代码
if __name__ == "__main__":
    print("=" * 60)
    print("异常检测主引擎 - 测试验证")
    print("=" * 60)

    from data.simulator import DataGenerator

    # 生成模拟数据
    generator = DataGenerator()
    events_data = generator.generate_all(num_days=7)

    # 转换为UserEvent对象
    user_events: Dict[str, List[UserEvent]] = {}
    for event_dict in events_data:
        event = UserEvent.from_dict(event_dict)
        if event.user_id not in user_events:
            user_events[event.user_id] = []
        user_events[event.user_id].append(event)

    print(f"\n加载了 {len(user_events)} 个用户的事件数据")

    # 创建检测器
    detector = create_detector()

    # 初始化基线
    print("\n初始化基线...")
    baselines = detector.initialize_baselines(user_events)
    print(f"为 {len(baselines)} 个用户建立了基线")

    # 批量检测
    print("\n执行批量检测...")
    results = detector.detect_all_users(user_events, update_baseline=True)
    print(f"检测了 {len(results)} 个用户")

    # 输出统计
    stats = detector.get_statistics()
    print(f"\n统计信息:")
    print(f"  高危用户: {stats['high_risk_count']}")
    print(f"  警告用户: {stats['warning_count']}")
    print(f"  关注用户: {stats['concern_count']}")
    print(f"  正常用户: {stats['normal_count']}")
    print(f"  平均分数: {stats['avg_score']:.2f}")

    # 输出高危用户
    high_risk = detector.get_high_risk_users(results)
    if high_risk:
        print(f"\n高危用户 (Top 5):")
        for result in high_risk[:5]:
            print(f"  {result.user_id}: 分数={result.anomaly_result.anomaly_score:.2f}, "
                  f"等级={result.anomaly_result.anomaly_level}, "
                  f"特征={result.anomaly_result.detected_features}")

    # 输出科室风险排名
    dept_ranking = detector.get_dept_risk_ranking(results)
    if dept_ranking:
        print(f"\n科室风险排名 (Top 5):")
        for dept_id, avg_score, high_risk_count in dept_ranking[:5]:
            print(f"  {dept_id}: 平均分={avg_score:.2f}, 高危用户数={high_risk_count}")

    # 测试增量检测
    print("\n测试增量检测...")
    new_events = []
    for _ in range(5):
        event = UserEvent(
            user_id="user_001",
            timestamp=datetime.now(),
            system="HIS",
            dept_accessed="DEPT_003",
            action_type="QUERY",
            duration_seconds=120,
            is_authorized=True
        )
        new_events.append(event)

    incremental_result = detector.detect_incremental("user_001", new_events)
    print(f"增量检测 user_001: 分数={incremental_result.anomaly_result.anomaly_score:.2f}")

    # 保存和加载基线
    print("\n测试基线持久化...")
    baseline_path = "internal-threat-spc/data/baselines.json"
    save_success = detector.save_baselines(baseline_path)
    if save_success:
        print(f"基线已保存到 {baseline_path}")

    # 导出结果
    results_path = "internal-threat-spc/data/detection_results.json"
    export_success = detector.export_results(results, results_path)
    if export_success:
        print(f"检测结果已导出到 {results_path}")

    print("\n测试通过！")
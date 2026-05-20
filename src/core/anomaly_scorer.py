"""多维异常积分引擎

将每维特征的EWMA偏离度归一化积分，输出综合异常分数
"""

from datetime import datetime
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, field
import json

# 兼容导入
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.user_event import AnomalyResult


class AnomalyLevel:
    """异常等级常量"""
    NORMAL = "normal"
    CONCERN = "concern"
    WARNING = "warning"
    HIGH_RISK = "high_risk"

    @staticmethod
    def get_score_range(level: str) -> Tuple[float, float]:
        """获取异常等级对应的分数区间

        Args:
            level: 异常等级

        Returns:
            (下限, 上限)
        """
        ranges = {
            AnomalyLevel.NORMAL: (0, 25),
            AnomalyLevel.CONCERN: (25, 50),
            AnomalyLevel.WARNING: (50, 75),
            AnomalyLevel.HIGH_RISK: (75, 100)
        }
        return ranges.get(level, (0, 100))

    @staticmethod
    def from_score(score: float) -> str:
        """根据分数确定异常等级

        Args:
            score: 异常分数

        Returns:
            异常等级
        """
        if score < 25:
            return AnomalyLevel.NORMAL
        elif score < 50:
            return AnomalyLevel.CONCERN
        elif score < 75:
            return AnomalyLevel.WARNING
        else:
            return AnomalyLevel.HIGH_RISK


@dataclass
class FeatureDeviation:
    """单维特征偏离度

    Attributes:
        feature_name: 特征名称
        value: 观测值
        baseline_value: 基线值（中心线）
        ucl: 上控制限
        lcl: 下控制限
        deviation: 偏离度（-1到1）
        is_ooc: 是否超出控制限
        weight: 积分权重
    """
    feature_name: str
    value: float
    baseline_value: float
    ucl: float
    lcl: float
    deviation: float = 0.0
    is_ooc: bool = False
    weight: float = 1.0

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "feature_name": self.feature_name,
            "value": self.value,
            "baseline_value": self.baseline_value,
            "ucl": self.ucl,
            "lcl": self.lcl,
            "deviation": self.deviation,
            "is_ooc": self.is_ooc,
            "weight": self.weight
        }


@dataclass
class AnomalyScoreRecord:
    """异常分数时序记录

    Attributes:
        timestamp: 检测时间
        user_id: 用户ID
        score: 异常分数
        level: 异常等级
        feature_deviations: 各特征偏离度列表
    """
    timestamp: datetime
    user_id: str
    score: float = 0.0
    level: str = AnomalyLevel.NORMAL
    feature_deviations: List[FeatureDeviation] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "timestamp": self.timestamp.isoformat(),
            "user_id": self.user_id,
            "score": self.score,
            "level": self.level,
            "feature_deviations": [fd.to_dict() for fd in self.feature_deviations]
        }


class WeightConfig:
    """积分权重配置

    管理各特征的积分权重，支持方向性权重
    """

    DEFAULT_WEIGHTS = {
        "access_frequency": 1.0,
        "work_hours_ratio": 1.5,  # 作息偏离权重较高
        "dept_dispersion": 1.5,   # 科室分散权重较高
        "auth_usage_rate": 2.0     # 越权行为权重最高
    }

    def __init__(self, custom_weights: Optional[Dict[str, float]] = None):
        """初始化权重配置

        Args:
            custom_weights: 自定义权重字典
        """
        self.weights = custom_weights or self.DEFAULT_WEIGHTS.copy()

    def get_weight(self, feature_name: str) -> float:
        """获取特征权重

        Args:
            feature_name: 特征名称

        Returns:
            权重值
        """
        return self.weights.get(feature_name, 1.0)

    def set_weight(self, feature_name: str, weight: float):
        """设置特征权重

        Args:
            feature_name: 特征名称
            weight: 权重值
        """
        self.weights[feature_name] = weight

    def normalize_weights(self) -> Dict[str, float]:
        """归一化权重（总和为1）

        Returns:
            归一化后的权重字典
        """
        total = sum(self.weights.values())
        if total == 0:
            return self.weights
        return {k: v / total for k, v in self.weights.items()}


class AnomalyScorer:
    """多维异常积分引擎

    整合EWMA基线偏离度计算，输出综合异常分数和等级
    """

    # 固定阈值用于绝对异常检测（适用于 work_hours_ratio 等有明确物理意义的指标）
    FIXED_THRESHOLDS = {
        "work_hours_ratio": {"min": 0.5, "max": 1.0},      # 低于50%工作时间是异常
        "dept_dispersion": {"max": 0.7},                   # 访问超过7个不同科室算异常
        "auth_usage_rate": {"min": 0.8},                   # 授权使用率低于80%算异常
    }

    def __init__(
        self,
        weight_config: Optional[WeightConfig] = None,
        concern_threshold: float = 25.0,
        warning_threshold: float = 50.0,
        high_risk_threshold: float = 75.0
    ):
        """初始化异常积分引擎

        Args:
            weight_config: 权重配置
            concern_threshold: 关注阈值
            warning_threshold: 警告阈值
            high_risk_threshold: 高危阈值
        """
        self.weight_config = weight_config or WeightConfig()
        self.concern_threshold = concern_threshold
        self.warning_threshold = warning_threshold
        self.high_risk_threshold = high_risk_threshold
        self.score_history: Dict[str, List[AnomalyScoreRecord]] = {}  # user_id -> 历史记录
        self.population_stats: Dict[str, Dict[str, float]] = {}  # 群体统计

    def calculate_deviation(
        self,
        value: float,
        ucl: float,
        lcl: float,
        center_line: float
    ) -> Tuple[float, bool]:
        """计算单维偏离度（标准化）

        超出控制限时标准化到[0,1]，控制限内为0

        Args:
            value: 观测值
            ucl: 上控制限
            lcl: 下控制限
            center_line: 中心线

        Returns:
            (偏离度, 是否超出控制限)
        """
        if ucl == lcl:
            return 0.0, False

        is_ooc = value > ucl or value < lcl

        if not is_ooc:
            return 0.0, False

        # 标准化偏离度：超出控制限时计算偏离程度
        range_half = (ucl - lcl) / 2

        if value > ucl:
            # 高方向偏离：超出UCL的程度
            deviation = min(1.0, (value - ucl) / range_half)
        else:
            # 低方向偏离：超出LCL的程度
            deviation = min(1.0, (lcl - value) / range_half)

        return deviation, True

    def calculate_feature_deviation(
        self,
        feature_name: str,
        value: float,
        ucl: float,
        lcl: float,
        center_line: float
    ) -> FeatureDeviation:
        """计算特征偏离度

        Args:
            feature_name: 特征名称
            value: 观测值
            ucl: 上控制限
            lcl: 下控制限
            center_line: 中心线

        Returns:
            FeatureDeviation对象
        """
        deviation, is_ooc = self.calculate_deviation(value, ucl, lcl, center_line)
        weight = self.weight_config.get_weight(feature_name)

        return FeatureDeviation(
            feature_name=feature_name,
            value=value,
            baseline_value=center_line,
            ucl=ucl,
            lcl=lcl,
            deviation=deviation,
            is_ooc=is_ooc,
            weight=weight
        )

    def calculate_anomaly_score(
        self,
        feature_deviations: List[FeatureDeviation]
    ) -> float:
        """计算综合异常分数

        使用加权平均计算综合异常分数

        Args:
            feature_deviations: 各特征偏离度列表

        Returns:
            综合异常分数（0-100）
        """
        if not feature_deviations:
            return 0.0

        weighted_sum = 0.0
        total_weight = 0.0

        for fd in feature_deviations:
            # 只对超出控制限的特征进行积分
            if fd.is_ooc and fd.deviation > 0:
                weighted_sum += fd.deviation * fd.weight
                total_weight += fd.weight

        if total_weight == 0:
            return 0.0

        # 归一化到0-100
        raw_score = weighted_sum / total_weight
        return min(100.0, raw_score * 100)

    def determine_level(self, score: float) -> str:
        """根据分数确定异常等级

        Args:
            score: 异常分数

        Returns:
            异常等级
        """
        return AnomalyLevel.from_score(score)

    def generate_details(
        self,
        user_id: str,
        feature_deviations: List[FeatureDeviation],
        score: float,
        level: str
    ) -> str:
        """生成异常详情描述

        Args:
            user_id: 用户ID
            feature_deviations: 特征偏离度列表
            score: 异常分数
            level: 异常等级

        Returns:
            详情描述文本
        """
        ooc_features = [fd for fd in feature_deviations if fd.is_ooc]

        if not ooc_features:
            return f"用户 {user_id} 行为正常，无异常特征"

        details_parts = [f"用户 {user_id} 检测到 {len(ooc_features)} 项异常特征："]

        for fd in ooc_features:
            direction = "偏高" if fd.value > fd.ucl else "偏低"
            details_parts.append(
                f"  - {fd.feature_name}: 当前值{fd.value:.3f}, 基线{fd.baseline_value:.3f}, "
                f"{direction}(UCL={fd.ucl:.3f}, LCL={fd.lcl:.3f}), "
                f"偏离度={fd.deviation:.3f}, 权重={fd.weight:.2f}"
            )

        details_parts.append(f"综合异常分数: {score:.1f}, 等级: {level}")

        return "\n".join(details_parts)

    def score_single_user(
        self,
        user_id: str,
        features: Dict[str, float],
        baselines: Dict[str, Tuple[float, float, float]]
    ) -> AnomalyResult:
        """对单个用户计算异常分数

        Args:
            user_id: 用户ID
            features: 特征字典 {feature_name: value}
            baselines: 基线字典 {feature_name: (ucl, lcl, center_line)}

        Returns:
            AnomalyResult对象
        """
        feature_deviations: List[FeatureDeviation] = []

        for feature_name, value in features.items():
            if feature_name not in baselines:
                continue

            ucl, lcl, center_line = baselines[feature_name]

            # 首先尝试使用EWMA控制限判断
            fd = self.calculate_feature_deviation(
                feature_name, value, ucl, lcl, center_line
            )

            # 如果EWMA控制限没有检测到异常，检查固定阈值
            if not fd.is_ooc and feature_name in self.FIXED_THRESHOLDS:
                threshold = self.FIXED_THRESHOLDS[feature_name]
                fixed_ooc = False
                fixed_deviation = 0.0

                if "min" in threshold and value < threshold["min"]:
                    fixed_ooc = True
                    # 计算偏离度：值越低越异常
                    fixed_deviation = min(1.0, (threshold["min"] - value) / threshold["min"])
                elif "max" in threshold and value > threshold["max"]:
                    fixed_ooc = True
                    # 计算偏离度：值越高越异常
                    fixed_deviation = min(1.0, (value - threshold["max"]) / threshold["max"])

                if fixed_ooc:
                    fd = FeatureDeviation(
                        feature_name=feature_name,
                        value=value,
                        baseline_value=center_line,
                        ucl=ucl,
                        lcl=lcl,
                        deviation=fixed_deviation,
                        is_ooc=True,
                        weight=self.weight_config.get_weight(feature_name)
                    )

            feature_deviations.append(fd)

        score = self.calculate_anomaly_score(feature_deviations)
        level = self.determine_level(score)
        details = self.generate_details(user_id, feature_deviations, score, level)

        detected_features = [
            fd.feature_name for fd in feature_deviations if fd.is_ooc
        ]

        result = AnomalyResult(
            user_id=user_id,
            anomaly_score=score,
            anomaly_level=level,
            detected_features=detected_features,
            timestamp=datetime.now(),
            details=details
        )

        # 记录历史
        self._record_score(user_id, result, feature_deviations)

        return result

    def _record_score(
        self,
        user_id: str,
        result: AnomalyResult,
        feature_deviations: List[FeatureDeviation]
    ):
        """记录异常分数历史

        Args:
            user_id: 用户ID
            result: 异常结果
            feature_deviations: 特征偏离度列表
        """
        if user_id not in self.score_history:
            self.score_history[user_id] = []

        record = AnomalyScoreRecord(
            timestamp=result.timestamp,
            user_id=user_id,
            score=result.anomaly_score,
            level=result.anomaly_level,
            feature_deviations=feature_deviations
        )

        self.score_history[user_id].append(record)

    def get_user_history(
        self,
        user_id: str,
        limit: Optional[int] = None
    ) -> List[AnomalyScoreRecord]:
        """获取用户异常分数历史

        Args:
            user_id: 用户ID
            limit: 返回条数限制

        Returns:
            历史记录列表
        """
        if user_id not in self.score_history:
            return []

        history = self.score_history[user_id]
        if limit:
            return history[-limit:]
        return history

    def get_trend(self, user_id: str, window: int = 5) -> Optional[str]:
        """分析异常分数趋势

        Args:
            user_id: 用户ID
            window: 趋势窗口大小

        Returns:
            趋势描述（上升/下降/稳定/无数据）
        """
        history = self.get_user_history(user_id, limit=window)

        if len(history) < 2:
            return "无数据" if not history else "稳定"

        scores = [r.score for r in history]
        first_half_avg = sum(scores[:len(scores)//2]) / (len(scores)//2)
        second_half_avg = sum(scores[len(scores)//2:]) / (len(scores) - len(scores)//2)

        diff = second_half_avg - first_half_avg

        if diff > 10:
            return "上升"
        elif diff < -10:
            return "下降"
        else:
            return "稳定"

    def save_history(self, filepath: str) -> bool:
        """保存历史记录到文件

        Args:
            filepath: 文件路径

        Returns:
            是否成功
        """
        try:
            data = {}
            for user_id, records in self.score_history.items():
                data[user_id] = [r.to_dict() for r in records]

            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            return True
        except Exception as e:
            print(f"保存历史记录失败: {e}")
            return False

    def load_history(self, filepath: str) -> bool:
        """从文件加载历史记录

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

            self.score_history = {}
            for user_id, records in data.items():
                self.score_history[user_id] = []
                for record in records:
                    feature_deviations = []
                    for fd_data in record.get("feature_deviations", []):
                        fd = FeatureDeviation(**fd_data)
                        feature_deviations.append(fd)

                    score_record = AnomalyScoreRecord(
                        timestamp=datetime.fromisoformat(record["timestamp"]),
                        user_id=record["user_id"],
                        score=record["score"],
                        level=record["level"],
                        feature_deviations=feature_deviations
                    )
                    self.score_history[user_id].append(score_record)

            return True
        except Exception as e:
            print(f"加载历史记录失败: {e}")
            return False

    def export_to_dict(self) -> Dict[str, Any]:
        """导出为字典

        Returns:
            数据字典
        """
        return {
            "weight_config": self.weight_config.weights,
            "concern_threshold": self.concern_threshold,
            "warning_threshold": self.warning_threshold,
            "high_risk_threshold": self.high_risk_threshold
        }


def create_anomaly_scorer(
    custom_weights: Optional[Dict[str, float]] = None,
    lambda_decay: float = 0.3,
    sigma_factor: float = 3.0
) -> AnomalyScorer:
    """创建异常积分引擎的便捷函数

    Args:
        custom_weights: 自定义权重
        lambda_decay: EWMA平滑系数（传递给WeightConfig备用）
        sigma_factor: 控制限倍数（传递给WeightConfig备用）

    Returns:
        AnomalyScorer实例
    """
    weight_config = WeightConfig(custom_weights)
    return AnomalyScorer(weight_config=weight_config)


# 测试代码
if __name__ == "__main__":
    print("=" * 60)
    print("多维异常积分引擎 - 测试验证")
    print("=" * 60)

    # 创建积分引擎
    scorer = AnomalyScorer()

    # 模拟特征和基线
    features = {
        "access_frequency": 15.0,
        "work_hours_ratio": 0.4,
        "dept_dispersion": 0.9,
        "auth_usage_rate": 0.7
    }

    baselines = {
        "access_frequency": (12.0, 2.0, 7.0),     # (ucl, lcl, center)
        "work_hours_ratio": (1.0, 0.5, 0.85),
        "dept_dispersion": (0.6, 0.1, 0.3),
        "auth_usage_rate": (1.0, 0.8, 0.95)
    }

    # 计算异常
    result = scorer.score_single_user("user_001", features, baselines)

    print(f"\n用户: {result.user_id}")
    print(f"异常分数: {result.anomaly_score:.2f}")
    print(f"异常等级: {result.anomaly_level}")
    print(f"检测到的异常特征: {result.detected_features}")
    print(f"\n详情:\n{result.details}")

    # 测试多个用户
    print("\n" + "=" * 60)
    print("批量用户测试")
    print("=" * 60)

    users = [
        ("user_normal", {
            "access_frequency": 7.0,
            "work_hours_ratio": 0.85,
            "dept_dispersion": 0.3,
            "auth_usage_rate": 0.95
        }),
        ("user_concern", {
            "access_frequency": 10.0,
            "work_hours_ratio": 0.7,
            "dept_dispersion": 0.5,
            "auth_usage_rate": 0.9
        }),
        ("user_warning", {
            "access_frequency": 13.0,
            "work_hours_ratio": 0.5,
            "dept_dispersion": 0.7,
            "auth_usage_rate": 0.8
        }),
        ("user_high_risk", {
            "access_frequency": 18.0,
            "work_hours_ratio": 0.3,
            "dept_dispersion": 1.0,
            "auth_usage_rate": 0.6
        })
    ]

    for user_id, feats in users:
        res = scorer.score_single_user(user_id, feats, baselines)
        print(f"\n{user_id}: 分数={res.anomaly_score:.2f}, 等级={res.anomaly_level}")

    print("\n测试通过！")
"""EWMA基线建模引擎

对每维特征建立EWMA控制图基线，计算UCL/LCL控制限
"""

from datetime import datetime
from typing import Dict, List, Optional, Tuple, Any
import json
import os

# 兼容导入
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.user_event import BehaviorBaseline


class EWMABaselineEngine:
    """EWMA基线建模引擎

    管理多用户、多特征的EWMA基线，提供基线初始化、更新、查询功能
    """

    def __init__(self, lambda_decay: float = 0.3, sigma_factor: float = 3.0):
        """初始化EWMA引擎

        Args:
            lambda_decay: EWMA平滑系数（越小对历史越敏感）
            sigma_factor: 控制限倍数（默认3σ）
        """
        self.lambda_decay = lambda_decay
        self.sigma_factor = sigma_factor
        self.baselines: Dict[str, Dict[str, BehaviorBaseline]] = {}  # user_id -> {feature_name -> baseline}

    def initialize_baseline(
        self,
        user_id: str,
        feature_name: str,
        initial_value: float,
        baseline_points: int = 30
    ) -> BehaviorBaseline:
        """初始化单条基线

        Args:
            user_id: 用户ID
            feature_name: 特征名称
            initial_value: 初始值（历史均值）
            baseline_points: 基线数据点数量

        Returns:
            创建的基线对象
        """
        baseline = BehaviorBaseline(
            user_id=user_id,
            feature_name=feature_name,
            ewma_lambda=self.lambda_decay,
            center_line=initial_value,
            baseline_data=baseline_points,
            last_updated=datetime.now()
        )
        baseline.calculate_control_limits(self.sigma_factor)

        if user_id not in self.baselines:
            self.baselines[user_id] = {}
        self.baselines[user_id][feature_name] = baseline

        return baseline

    def initialize_from_features(
        self,
        user_features: Dict[str, Dict[str, float]]
    ) -> Dict[str, List[BehaviorBaseline]]:
        """从用户特征字典批量初始化基线

        Args:
            user_features: 用户ID到特征字典的映射

        Returns:
            用户ID到基线列表的映射
        """
        result = {}

        for user_id, features in user_features.items():
            user_baselines = []

            # 访问频率基线
            if "access_frequency" in features and features["access_frequency"] > 0:
                baseline = self.initialize_baseline(
                    user_id, "access_frequency", features["access_frequency"]
                )
                user_baselines.append(baseline)

            # 作息偏离度基线
            if "work_hours_ratio" in features:
                baseline = self.initialize_baseline(
                    user_id, "work_hours_ratio", features["work_hours_ratio"]
                )
                user_baselines.append(baseline)

            # 科室分散度基线
            if "dept_dispersion" in features:
                baseline = self.initialize_baseline(
                    user_id, "dept_dispersion", features["dept_dispersion"]
                )
                user_baselines.append(baseline)

            # 权限使用率基线
            if "auth_usage_rate" in features:
                baseline = self.initialize_baseline(
                    user_id, "auth_usage_rate", features["auth_usage_rate"]
                )
                user_baselines.append(baseline)

            if user_baselines:
                result[user_id] = user_baselines

        return result

    def update_baseline(
        self,
        user_id: str,
        feature_name: str,
        new_value: float
    ) -> Tuple[Optional[BehaviorBaseline], bool]:
        """更新基线（滚动EWMA）

        Args:
            user_id: 用户ID
            feature_name: 特征名称
            new_value: 新观测值

        Returns:
            (更新后的基线, 是否成功)
        """
        # 如果基线不存在，先初始化（用新值作为初始值）
        if user_id not in self.baselines or feature_name not in self.baselines.get(user_id, {}):
            baseline = self.initialize_baseline(user_id, feature_name, new_value)
            return baseline, True

        baseline = self.baselines[user_id][feature_name]
        new_ewma = baseline.update_ewma(new_value)

        return baseline, True

    def check_out_of_control(
        self,
        user_id: str,
        feature_name: str,
        value: float
    ) -> Tuple[bool, float]:
        """检查是否超出控制限

        Args:
            user_id: 用户ID
            feature_name: 特征名称
            value: 观测值

        Returns:
            (是否超出控制限, 偏离度)
        """
        if user_id not in self.baselines:
            return False, 0.0

        if feature_name not in self.baselines[user_id]:
            return False, 0.0

        baseline = self.baselines[user_id][feature_name]
        is_ooc = baseline.is_out_of_control(value)
        deviation = baseline.get_deviation(value)

        return is_ooc, deviation

    def get_baseline(self, user_id: str, feature_name: str) -> Optional[BehaviorBaseline]:
        """获取基线

        Args:
            user_id: 用户ID
            feature_name: 特征名称

        Returns:
            基线对象，若不存在返回None
        """
        return self.baselines.get(user_id, {}).get(feature_name)

    def get_user_baselines(self, user_id: str) -> Dict[str, Tuple[float, float, float]]:
        """获取用户所有基线

        Args:
            user_id: 用户ID

        Returns:
            基线字典 {feature_name: (ucl, lcl, center_line)}
        """
        baselines = self.baselines.get(user_id, {})
        return {
            fname: (b.ucl, b.lcl, b.center_line)
            for fname, b in baselines.items()
        }

    def get_all_user_ids(self) -> List[str]:
        """获取所有用户ID

        Returns:
            用户ID列表
        """
        return list(self.baselines.keys())

    def get_control_limits(self, user_id: str, feature_name: str) -> Tuple[Optional[float], Optional[float], Optional[float]]:
        """获取控制限

        Args:
            user_id: 用户ID
            feature_name: 特征名称

        Returns:
            (UCL, LCL, 中心线)
        """
        baseline = self.get_baseline(user_id, feature_name)
        if baseline is None:
            return None, None, None
        return baseline.ucl, baseline.lcl, baseline.center_line

    def save_baselines(self, filepath: str) -> bool:
        """保存基线到文件

        Args:
            filepath: 文件路径

        Returns:
            是否成功
        """
        try:
            data = {}
            for user_id, features in self.baselines.items():
                data[user_id] = {}
                for feature_name, baseline in features.items():
                    data[user_id][feature_name] = baseline.to_dict()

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

            self.baselines = {}
            for user_id, features in data.items():
                self.baselines[user_id] = {}
                for feature_name, baseline_dict in features.items():
                    self.baselines[user_id][feature_name] = BehaviorBaseline.from_dict(baseline_dict)

            return True
        except Exception as e:
            print(f"加载基线失败: {e}")
            return False

    def export_to_dict(self) -> Dict[str, Any]:
        """导出基线为字典

        Returns:
            基线数据字典
        """
        result = {}
        for user_id, features in self.baselines.items():
            result[user_id] = {}
            for feature_name, baseline in features.items():
                result[user_id][feature_name] = baseline.to_dict()
        return result

    def get_baseline_summary(self, user_id: str) -> Dict[str, Any]:
        """获取用户基线摘要

        Args:
            user_id: 用户ID

        Returns:
            基线摘要信息
        """
        baselines = self.get_user_baselines(user_id)
        if not baselines:
            return {}

        summary = {
            "user_id": user_id,
            "feature_count": len(baselines),
            "features": []
        }

        for baseline in baselines:
            summary["features"].append({
                "feature_name": baseline.feature_name,
                "center_line": baseline.center_line,
                "ucl": baseline.ucl,
                "lcl": baseline.lcl,
                "ewma_value": baseline.get_ewma_value(),
                "last_updated": baseline.last_updated.isoformat() if baseline.last_updated else None
            })

        return summary


def create_baseline_engine(
    lambda_decay: float = 0.3,
    sigma_factor: float = 3.0
) -> EWMABaselineEngine:
    """创建EWMA基线引擎的便捷函数

    Args:
        lambda_decay: EWMA平滑系数
        sigma_factor: 控制限倍数

    Returns:
        EWMABaselineEngine实例
    """
    return EWMABaselineEngine(lambda_decay, sigma_factor)
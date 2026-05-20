"""用户行为数据模型

定义用户行为事件、用户画像、行为基线等核心数据结构
"""

from dataclasses import dataclass, field, asdict
from datetime import datetime, time
from typing import Optional, List, Dict, Any
from enum import Enum
import json


class ActionType(Enum):
    """操作类型枚举"""
    LOGIN = "login"
    LOGOUT = "logout"
    QUERY = "query"
    MODIFY = "modify"
    DELETE = "delete"
    EXPORT = "export"
    PRINT = "print"
    APPROVE = "approve"
    REJECT = "reject"
    OTHER = "other"


class SystemType(Enum):
    """系统类型枚举"""
    HIS = "his"
    EMR = "emr"
    LIS = "lis"
    RIS = "ris"
    PACS = "pacs"
    PHARMACY = "pharmacy"
    CMS = "cms"  # 成本核算
    HRP = "hrp"  # 资源计划
    OA = "oa"
    OTHER = "other"


@dataclass
class UserEvent:
    """用户行为事件

    Attributes:
        user_id: 用户ID
        timestamp: 事件时间
        system: 访问的系统
        dept_accessed: 访问的科室
        action_type: 操作类型
        duration_seconds: 持续时长（秒）
        is_authorized: 是否授权
    """
    user_id: str
    timestamp: datetime
    system: str
    dept_accessed: str
    action_type: str
    duration_seconds: int = 0
    is_authorized: bool = True

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "user_id": self.user_id,
            "timestamp": self.timestamp.isoformat(),
            "system": self.system,
            "dept_accessed": self.dept_accessed,
            "action_type": self.action_type,
            "duration_seconds": self.duration_seconds,
            "is_authorized": self.is_authorized
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "UserEvent":
        """从字典创建"""
        return cls(
            user_id=data["user_id"],
            timestamp=datetime.fromisoformat(data["timestamp"]),
            system=data["system"],
            dept_accessed=data["dept_accessed"],
            action_type=data["action_type"],
            duration_seconds=data.get("duration_seconds", 0),
            is_authorized=data.get("is_authorized", True)
        )

    def is_work_hours(self) -> bool:
        """判断是否在工作时间内（8:00-18:00）"""
        hour = self.timestamp.hour
        return 8 <= hour < 18

    def is_off_hours(self) -> bool:
        """判断是否在非工作时间"""
        return not self.is_work_hours()


@dataclass
class UserProfile:
    """用户画像

    Attributes:
        user_id: 用户ID
        normal_work_start: 正常上班开始时间
        normal_work_end: 正常上班结束时间
        normal_depts: 常用科室列表
        permission_level: 权限等级（1-5）
        risk_tags: 风险标签
    """
    user_id: str
    normal_work_start: time = field(default_factory=lambda: time(8, 0))
    normal_work_end: time = field(default_factory=lambda: time(18, 0))
    normal_depts: List[str] = field(default_factory=list)
    permission_level: int = 1
    risk_tags: List[str] = field(default_factory=list)

    def get_work_hour_range(self) -> tuple:
        """获取工作时间范围"""
        return (self.normal_work_start, self.normal_work_end)

    def is_in_normal_dept(self, dept: str) -> bool:
        """检查科室是否在常用科室中"""
        return dept in self.normal_depts

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "user_id": self.user_id,
            "normal_work_start": self.normal_work_start.strftime("%H:%M"),
            "normal_work_end": self.normal_work_end.strftime("%H:%M"),
            "normal_depts": self.normal_depts,
            "permission_level": self.permission_level,
            "risk_tags": self.risk_tags
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "UserProfile":
        """从字典创建"""
        return cls(
            user_id=data["user_id"],
            normal_work_start=datetime.strptime(data["normal_work_start"], "%H:%M").time(),
            normal_work_end=datetime.strptime(data["normal_work_end"], "%H:%M").time(),
            normal_depts=data.get("normal_depts", []),
            permission_level=data.get("permission_level", 1),
            risk_tags=data.get("risk_tags", [])
        )


@dataclass
class BehaviorBaseline:
    """行为基线（EWMA参数）

    Attributes:
        user_id: 用户ID
        feature_name: 特征名称
        ewma_lambda: EWMA平滑系数（0<λ≤1，越小对历史越敏感）
        center_line: 中心线（均值）
        ucl: 上控制限
        lcl: 下控制限
        baseline_data: 基线数据点数量
        last_updated: 最后更新时间
    """
    user_id: str
    feature_name: str
    ewma_lambda: float = 0.3
    center_line: float = 0.0
    ucl: float = 0.0
    lcl: float = 0.0
    baseline_data: int = 30
    last_updated: Optional[datetime] = None

    # EWMA内部状态
    _ewma_value: float = 0.0

    def __post_init__(self):
        """初始化EWMA值"""
        if self._ewma_value == 0.0 and self.center_line != 0.0:
            self._ewma_value = self.center_line

    def get_ewma_value(self) -> float:
        """获取当前EWMA值"""
        return self._ewma_value

    def update_ewma(self, new_value: float) -> float:
        """更新EWMA值

        Args:
            new_value: 新的观测值

        Returns:
            新的EWMA值
        """
        self._ewma_value = self.ewma_lambda * new_value + (1 - self.ewma_lambda) * self._ewma_value
        self.last_updated = datetime.now()
        return self._ewma_value

    def is_out_of_control(self, value: float) -> bool:
        """判断是否超出控制限

        Args:
            value: 观测值

        Returns:
            是否超出控制限
        """
        return value > self.ucl or value < self.lcl

    def get_deviation(self, value: float) -> float:
        """计算偏离度（标准化）

        Args:
            value: 观测值

        Returns:
            偏离度（相对于控制限的距离）
        """
        if self.ucl == self.lcl:
            return 0.0
        range_half = (self.ucl - self.lcl) / 2
        center = self.center_line
        deviation = (value - center) / range_half if range_half > 0 else 0.0
        return max(-1.0, min(1.0, deviation))  # 限制在[-1, 1]

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "user_id": self.user_id,
            "feature_name": self.feature_name,
            "ewma_lambda": self.ewma_lambda,
            "center_line": self.center_line,
            "ucl": self.ucl,
            "lcl": self.lcl,
            "baseline_data": self.baseline_data,
            "last_updated": self.last_updated.isoformat() if self.last_updated else None
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "BehaviorBaseline":
        """从字典创建"""
        baseline = cls(
            user_id=data["user_id"],
            feature_name=data["feature_name"],
            ewma_lambda=data.get("ewma_lambda", 0.3),
            center_line=data.get("center_line", 0.0),
            ucl=data.get("ucl", 0.0),
            lcl=data.get("lcl", 0.0),
            baseline_data=data.get("baseline_data", 30),
            last_updated=datetime.fromisoformat(data["last_updated"]) if data.get("last_updated") else None
        )
        return baseline

    def calculate_control_limits(self, sigma: float = 3.0):
        """计算控制限

        Args:
            sigma: 控制限倍数（默认3σ）
        """
        # EWMA控制限公式：UCL/LCL = μ ± 3σ/√(2λ)
        # 但这里我们需要一个更合理的sigma估计
        # 对于EWMA，sigma应该代表过程的自然变异
        # 我们用中心线的一定比例作为sigma估计（这样控制限是相对的）
        # 例如：如果center_line是0.04（很小），sigma也应该很小
        # 如果center_line是10（很大），sigma也应该更大

        # 使用相对sigma：中心线的某个比例作为自然变异估计
        # 假设正常过程变异约为中心线的50%（这是一个简化假设）
        abs_center = abs(self.center_line)
        if abs_center > 0.001:
            # sigma是中心线的30%（这样控制限约为center_line ± 30%的center_line）
            process_sigma = abs_center * 0.3
        else:
            # 对于很小的值，使用绝对值0.1作为sigma
            process_sigma = 0.1

        factor = sigma * process_sigma / ((2 * self.ewma_lambda) ** 0.5)
        self.ucl = self.center_line + factor
        self.lcl = self.center_line - factor


@dataclass
class AnomalyResult:
    """异常检测结果

    Attributes:
        user_id: 用户ID
        anomaly_score: 异常分数（0-100）
        anomaly_level: 异常等级（normal/concern/warning/high_risk）
        detected_features: 检测到的异常特征
        timestamp: 检测时间
        details: 详细说明
    """
    user_id: str
    anomaly_score: float = 0.0
    anomaly_level: str = "normal"
    detected_features: List[str] = field(default_factory=list)
    timestamp: datetime = field(default_factory=datetime.now)
    details: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "user_id": self.user_id,
            "anomaly_score": self.anomaly_score,
            "anomaly_level": self.anomaly_level,
            "detected_features": self.detected_features,
            "timestamp": self.timestamp.isoformat(),
            "details": self.details
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AnomalyResult":
        """从字典创建"""
        return cls(
            user_id=data["user_id"],
            anomaly_score=data.get("anomaly_score", 0.0),
            anomaly_level=data.get("anomaly_level", "normal"),
            detected_features=data.get("detected_features", []),
            timestamp=datetime.fromisoformat(data["timestamp"]) if isinstance(data.get("timestamp"), str) else datetime.now(),
            details=data.get("details", "")
        )


def serialize_baselines(baselines: List[BehaviorBaseline]) -> str:
    """序列化基线列表为JSON"""
    return json.dumps([b.to_dict() for b in baselines], ensure_ascii=False, indent=2)


def deserialize_baselines(json_str: str) -> List[BehaviorBaseline]:
    """从JSON反序列化基线列表"""
    data_list = json.loads(json_str)
    return [BehaviorBaseline.from_dict(d) for d in data_list]
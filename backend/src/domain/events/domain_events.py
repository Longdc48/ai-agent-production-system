"""领域事件 —— Observer 模式的消息载体。"""

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass(kw_only=True)
class DomainEvent:
    """领域事件基类。

    所有 Agent 间通信通过 EventBus.publish(DomainEvent) 完成。
    子类按 event_type 字符串匹配订阅者。
    """

    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    event_type: str = "generic"
    occurred_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    source: str = ""               # agent_id 或 node_id
    payload: dict = field(default_factory=dict)
    severity: str = "info"         # info | warn | critical


# —— MVP 事件子类（按 event_type 区分） ——

@dataclass(kw_only=True)
class MetricsCollected(DomainEvent):
    """指标采集完成事件。每 30s 发布一次。"""

    event_type: str = "MetricsCollected"


@dataclass(kw_only=True)
class AnomalyDetected(DomainEvent):
    """异常检测事件。MonitorAgent.act() 发布。"""

    event_type: str = "AnomalyDetected"
    severity: str = "warn"


@dataclass(kw_only=True)
class StrategySwitched(DomainEvent):
    """策略切换事件。StrategyRegistry 发布（Post-MVP）。"""

    event_type: str = "StrategySwitched"


@dataclass(kw_only=True)
class AgentExecutionFailed(DomainEvent):
    """Agent 执行失败事件。"""

    event_type: str = "AgentExecutionFailed"
    severity: str = "critical"


@dataclass(kw_only=True)
class BottleneckDetected(DomainEvent):
    """瓶颈检测事件。MonitorAgent 检测到产线瓶颈时发布。"""

    event_type: str = "BottleneckDetected"
    severity: str = "info"


@dataclass(kw_only=True)
class OptimizationProposed(DomainEvent):
    """优化方案提议事件。OptimAgent 生成优化方案后发布。"""

    event_type: str = "OptimizationProposed"
    severity: str = "info"


@dataclass(kw_only=True)
class ScheduleChanged(DomainEvent):
    """排程变更事件。ScheduleAgent 完成排程后发布。"""

    event_type: str = "ScheduleChanged"
    severity: str = "info"

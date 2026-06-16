"""瓶颈检测策略接口 —— Strategy 模式。

MVP: 仅 ThroughputDetector（最慢工位=瓶颈）。
Post-MVP: QueueLengthDetector, UtilizationDetector, TOCCompositeDetector。
"""

from abc import ABC, abstractmethod

from domain.nodes.production_node import Bottleneck, ProductionNode


class IBottleneckDetectionStrategy(ABC):
    """瓶颈检测策略接口。

    所有检测算法实现此接口，通过 StrategyRegistry 注册和切换。
    """

    def __init__(self, name: str, display_name: str = ""):
        self.name = name
        self.display_name = display_name or name

    @abstractmethod
    def detect(
        self,
        nodes: list[ProductionNode],
        metrics_history: dict[str, list] | None = None,
    ) -> list[Bottleneck]:
        """检测产线中的瓶颈节点。

        Args:
            nodes: 待检测的产线节点列表
            metrics_history: 历史指标数据 {node_id: [MetricsSnapshot, ...]}
        Returns:
            按严重度降序排列的瓶颈列表
        """
        ...

    @abstractmethod
    def rank(self, bottlenecks: list[Bottleneck]) -> list[Bottleneck]:
        """按严重度排序瓶颈列表。"""
        ...

"""UtilizationDetector —— 设备利用率瓶颈检测（Strategy 模式）。

Phase 6 新增：识别利用率过高（>90%）的工位。
设备已无余量应对波动，插单或上游加速将导致全线停滞。
"""

import logging

from strategies.bottleneck.base import IBottleneckDetectionStrategy
from domain.nodes.production_node import Bottleneck, ProductionNode

logger = logging.getLogger(__name__)


class UtilizationDetector(IBottleneckDetectionStrategy):
    """设备利用率检测器。

    原理: utilization > threshold 的工位已接近满负荷，
    任何波动（插单/上游加速/设备微停）都可能导致全线停滞。

    严重度 = (utilization - threshold) / (1 - threshold)
    """

    def __init__(self, utilization_threshold: float = 0.90, min_severity: float = 0.05):
        super().__init__(
            name="utilization-detector",
            display_name="设备利用率检测器",
        )
        self._threshold = utilization_threshold
        self._min_severity = min_severity

    def detect(
        self,
        nodes: list[ProductionNode],
        metrics_history: dict[str, list] | None = None,
    ) -> list[Bottleneck]:
        """检测利用率过高的瓶颈。"""
        if not nodes:
            return []

        bottlenecks: list[Bottleneck] = []
        for node in nodes:
            snapshot = node.get_metrics_snapshot()
            utilization = snapshot.utilization

            if utilization < self._threshold:
                continue

            # 严重度：线性映射 [threshold, 1.0] → [0, 1]
            severity = (utilization - self._threshold) / (1.0 - self._threshold)
            severity = min(severity, 1.0)

            if severity < self._min_severity:
                continue

            cause = (
                f"设备接近满负荷: 利用率={utilization:.1%}, "
                f"阈值={self._threshold:.0%}, 无余量应对波动"
            )
            bottlenecks.append(Bottleneck(
                node_id=node.id,
                node_name=node.name,
                severity=round(severity, 4),
                cause=cause,
                metrics={
                    "utilization": utilization,
                    "threshold": self._threshold,
                    "throughput": snapshot.throughput,
                    "oee": snapshot.oee,
                },
            ))

        return self.rank(bottlenecks)

    def rank(self, bottlenecks: list[Bottleneck]) -> list[Bottleneck]:
        return sorted(bottlenecks, key=lambda b: b.severity, reverse=True)

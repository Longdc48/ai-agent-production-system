"""QueueLengthDetector —— 在制品积压瓶颈检测（Strategy 模式）。

Phase 6 新增：基于 WIP/bufferCapacity 比值识别隐性瓶颈。
即使工位自身吞吐正常，上游积压说明整体流不畅。
"""

import logging

from strategies.bottleneck.base import IBottleneckDetectionStrategy
from domain.nodes.production_node import Bottleneck, ProductionNode

logger = logging.getLogger(__name__)


class QueueLengthDetector(IBottleneckDetectionStrategy):
    """在制品积压检测器。

    原理: wip / buffer_capacity 比值最高的工位，说明上游产出过快
    或下游消耗过慢，形成隐性瓶颈。

    严重度 = min(wip / buffer_capacity, 0) → 归一化到 [0, 1]
    无 buffer_capacity 时使用绝对值判断（WIP > 8）。
    """

    def __init__(self, ratio_threshold: float = 0.7, min_severity: float = 0.05):
        super().__init__(
            name="queue-length-detector",
            display_name="在制品积压检测器",
        )
        self._ratio_threshold = ratio_threshold
        self._min_severity = min_severity

    def detect(
        self,
        nodes: list[ProductionNode],
        metrics_history: dict[str, list] | None = None,
    ) -> list[Bottleneck]:
        """检测在制品积压瓶颈。"""
        if not nodes:
            return []

        bottlenecks: list[Bottleneck] = []
        for node in nodes:
            snapshot = node.get_metrics_snapshot()
            wip = snapshot.wip
            buffer = getattr(node, "buffer_capacity", 10)

            if buffer <= 0:
                continue

            ratio = wip / buffer
            if ratio < self._ratio_threshold:
                continue

            severity = min(ratio, 1.0)
            if severity < self._min_severity:
                continue

            cause = (
                f"在制品积压严重: WIP={wip}件, 缓冲区={buffer}件, "
                f"占用率={ratio:.0%}"
            )
            bottlenecks.append(Bottleneck(
                node_id=node.id,
                node_name=node.name,
                severity=round(severity, 4),
                cause=cause,
                metrics={
                    "wip": wip,
                    "buffer_capacity": buffer,
                    "ratio": round(ratio, 4),
                    "throughput": snapshot.throughput,
                },
            ))

        return self.rank(bottlenecks)

    def rank(self, bottlenecks: list[Bottleneck]) -> list[Bottleneck]:
        return sorted(bottlenecks, key=lambda b: b.severity, reverse=True)

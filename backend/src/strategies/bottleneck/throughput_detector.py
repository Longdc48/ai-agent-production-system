"""ThroughputDetector —— 基于吞吐量的瓶颈检测（Strategy 模式）。

MVP 实现的唯一瓶颈检测策略:
- 找出产线中吞吐量最低的工位
- 按 (1 - throughput/max_throughput) 计算严重度
- 支持最小偏差阈值，微小差异不算瓶颈
"""

import logging

from strategies.bottleneck.base import IBottleneckDetectionStrategy
from domain.nodes.production_node import Bottleneck, ProductionNode
from domain.value_objects.metrics_snapshot import MetricsSnapshot

logger = logging.getLogger(__name__)


class ThroughputDetector(IBottleneckDetectionStrategy):
    """基于吞吐量的瓶颈检测器。

    原理: 在串联产线中，最慢的工位决定整条产线的产能。
    找出 throughput 最低且与最高值差距显著的工位。

    严重度计算:
        severity = (max_throughput - station_throughput) / max_throughput
        如果 max_throughput 为 0，严重度 = 0
    """

    def __init__(self, min_severity_threshold: float = 0.05):
        super().__init__(
            name="throughput-detector",
            display_name="吞吐量瓶颈检测器",
        )
        self._min_threshold = min_severity_threshold

    def detect(
        self,
        nodes: list[ProductionNode],
        metrics_history: dict[str, list] | None = None,
    ) -> list[Bottleneck]:
        """检测吞吐量瓶颈。

        Args:
            nodes: 待检测的生产节点列表（通常为 WorkStationNode）
            metrics_history: 历史数据（可选，用于计算趋势）

        Returns:
            按严重度降序排列的瓶颈列表
        """
        if not nodes:
            return []

        # 获取各节点当前吞吐量
        node_throughputs: list[tuple[ProductionNode, float]] = []
        for node in nodes:
            snapshot = node.get_metrics_snapshot()
            node_throughputs.append((node, snapshot.throughput))

        if not node_throughputs:
            return []

        # 找到最大吞吐量作为基准
        max_throughput = max(tp for _, tp in node_throughputs)
        if max_throughput <= 0:
            logger.debug("All throughputs are zero, no bottlenecks detected")
            return []

        # 计算每个节点的严重度
        bottlenecks: list[Bottleneck] = []
        for node, throughput in node_throughputs:
            severity = (max_throughput - throughput) / max_throughput

            # 过滤微小差异
            if severity < self._min_threshold:
                continue

            snapshot = node.get_metrics_snapshot()

            # 确定根因简述
            cause = self._diagnose_cause(snapshot, throughput, max_throughput)

            bottlenecks.append(Bottleneck(
                node_id=node.id,
                node_name=node.name,
                severity=round(severity, 4),
                cause=cause,
                metrics={
                    "throughput": throughput,
                    "max_throughput": max_throughput,
                    "oee": snapshot.oee,
                    "utilization": snapshot.utilization,
                    "defect_rate": snapshot.defect_rate,
                },
            ))

        # 按严重度降序排列
        return self.rank(bottlenecks)

    def rank(self, bottlenecks: list[Bottleneck]) -> list[Bottleneck]:
        """按严重度降序排列。"""
        return sorted(bottlenecks, key=lambda b: b.severity, reverse=True)

    def _diagnose_cause(
        self,
        snapshot: MetricsSnapshot,
        throughput: float,
        max_throughput: float,
    ) -> str:
        """基于指标数据推断瓶颈根因。"""
        reasons = []

        if snapshot.oee < 0.75:
            reasons.append(f"OEE 偏低({snapshot.oee:.1%})")
        if snapshot.utilization < 0.80:
            reasons.append(f"利用率不足({snapshot.utilization:.1%})")
        if snapshot.defect_rate > 0.03:
            reasons.append(f"不良率偏高({snapshot.defect_rate:.2%})")
        if snapshot.machine_status != "running":
            reasons.append(f"设备状态异常({snapshot.machine_status})")

        if reasons:
            return "；".join(reasons)
        else:
            ratio = throughput / max_throughput
            return f"吞吐量仅为最高值的 {ratio:.0%}，但在正常波动范围内"

"""Composite 模式 —— 生产层级树。

Factory → Workshop → ProductionLine → WorkStation 的树形结构，
用统一接口操作任意层级，指标自动聚合。
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum

from domain.value_objects.metrics_snapshot import MetricsSnapshot


class NodeType(str, Enum):
    FACTORY = "factory"
    WORKSHOP = "workshop"
    LINE = "line"
    STATION = "station"


@dataclass(kw_only=True)
class Bottleneck:
    """瓶颈检测结果（计算派生值，非持久化实体）。"""

    node_id: str
    node_name: str
    severity: float           # 严重度评分 0.0 ~ 1.0
    cause: str = ""           # 根因描述
    metrics: dict = field(default_factory=dict)


# ============================================================
#  ABC
# ============================================================

class ProductionNode(ABC):
    """生产节点抽象基类 —— Composite 模式统一接口。

    所有层级节点（工厂/车间/产线/工位）继承此类。
    CompositeNode 聚合子节点，WorkStationNode 是叶子。
    """

    def __init__(self, node_id: str, name: str, node_type: NodeType):
        self.id = node_id
        self.name = name
        self.type = node_type
        self.parent: "ProductionNode | None" = None

    # —— 核心接口（子类实现） ——

    @abstractmethod
    def get_metrics_snapshot(self) -> MetricsSnapshot:
        """获取当前节点的指标快照。叶子节点从 DataSource 拉取，组合节点递归聚合。"""
        ...

    @abstractmethod
    def find_bottleneck(self) -> Bottleneck | None:
        """查找当前子树中的最大瓶颈。"""
        ...

    @abstractmethod
    def is_bottleneck(self) -> bool:
        """当前节点自身是否为瓶颈。"""
        ...

    # —— 派生指标 ——

    def get_oee(self) -> float:
        return self.get_metrics_snapshot().oee

    def get_throughput(self) -> float:
        return self.get_metrics_snapshot().throughput

    def get_utilization(self) -> float:
        return self.get_metrics_snapshot().utilization

    # —— 树操作（组合节点覆写，叶子抛异常） ——

    @abstractmethod
    def get_children(self) -> list["ProductionNode"]:
        ...

    @abstractmethod
    def add_child(self, node: "ProductionNode") -> None:
        ...

    @abstractmethod
    def remove_child(self, node_id: str) -> None:
        ...

    @abstractmethod
    def find_node(self, node_id: str) -> "ProductionNode | None":
        ...

    # —— 访问者 ——

    def accept(self, visitor: "ProductionVisitor") -> object:
        """双分派: visitor.visit_X(self)。"""
        return visitor.visit(self)


class ProductionVisitor(ABC):
    """访问者基类 —— 新增操作不修改 Composite 树。"""

    @abstractmethod
    def visit(self, node: ProductionNode) -> object:
        ...


# ============================================================
#  Composite Node
# ============================================================

class CompositeNode(ProductionNode):
    """组合节点 —— 工厂/车间/产线，包含子节点。

    指标聚合规则:
    - throughput: 串联产线取 min（瓶颈决定产能），跨产线取 sum
    - OEE: 简单算术平均
    - utilization: 按 throughput 加权平均
    - defect_rate: 按 throughput 加权平均
    - wip: sum（在制品总量）
    """

    def __init__(self, node_id: str, name: str, node_type: NodeType):
        super().__init__(node_id, name, node_type)
        self._children: dict[str, ProductionNode] = {}

    # —— 核心接口 ——

    def get_metrics_snapshot(self) -> MetricsSnapshot:
        children = list(self._children.values())
        if not children:
            return MetricsSnapshot(
                node_id=self.id, oee=0.0, throughput=0.0,
                utilization=0.0, defect_rate=0.0, wip=0, cycle_time=0.0,
            )

        snapshots = [c.get_metrics_snapshot() for c in children]

        # 根据节点类型选择聚合方式
        if self.type == NodeType.LINE:
            # 串联产线: throughput 由最慢工位决定
            throughput = min(s.throughput for s in snapshots)
        else:
            # 车间/工厂: 各产线产能之和
            throughput = sum(s.throughput for s in snapshots)

        total_throughput = sum(s.throughput for s in snapshots)
        oee = sum(s.oee for s in snapshots) / len(snapshots)
        utilization = (
            sum(s.utilization * s.throughput for s in snapshots) / total_throughput
            if total_throughput > 0 else 0.0
        )
        defect_rate = (
            sum(s.defect_rate * s.throughput for s in snapshots) / total_throughput
            if total_throughput > 0 else 0.0
        )
        wip = sum(s.wip for s in snapshots)
        # 组合节点的 cycle_time 取平均
        cycle_time = sum(s.cycle_time for s in snapshots) / len(snapshots)

        return MetricsSnapshot(
            node_id=self.id,
            oee=oee,
            throughput=throughput,
            utilization=utilization,
            defect_rate=defect_rate,
            wip=wip,
            cycle_time=cycle_time,
        )

    def find_bottleneck(self) -> Bottleneck | None:
        """递归查找子节点中严重度最高的瓶颈。"""
        candidates: list[Bottleneck] = []
        for child in self._children.values():
            child_bn = child.find_bottleneck()
            if child_bn is not None:
                candidates.append(child_bn)
        if not candidates:
            return None
        return max(candidates, key=lambda b: b.severity)

    def is_bottleneck(self) -> bool:
        """组合节点自身不是瓶颈——瓶颈总在叶子节点（工位）。"""
        return False

    # —— 树操作 ——

    def get_children(self) -> list["ProductionNode"]:
        return list(self._children.values())

    def add_child(self, node: "ProductionNode") -> None:
        node.parent = self
        self._children[node.id] = node

    def remove_child(self, node_id: str) -> None:
        self._children.pop(node_id, None)

    def find_node(self, node_id: str) -> "ProductionNode | None":
        if self.id == node_id:
            return self
        for child in self._children.values():
            found = child.find_node(node_id)
            if found is not None:
                return found
        return None


# ============================================================
#  Leaf Node
# ============================================================

class WorkStationNode(ProductionNode):
    """叶子节点 —— 工位/工序。

    指标从 DataSource 直接拉取，不聚合。
    """

    def __init__(
        self,
        node_id: str,
        name: str,
        standard_cycle_time: float,
        buffer_capacity: int,
        data_source: "DataSource | None" = None,  # noqa: F821
    ):
        super().__init__(node_id, name, NodeType.STATION)
        self.standard_cycle_time = standard_cycle_time
        self.buffer_capacity = buffer_capacity
        self.upstream: "WorkStationNode | None" = None
        self.downstream: "WorkStationNode | None" = None
        self._data_source = data_source
        self._latest_snapshot: MetricsSnapshot | None = None

    def set_data_source(self, data_source: "DataSource") -> None:  # noqa: F821
        self._data_source = data_source

    def update_metrics(self, snapshot: MetricsSnapshot) -> None:
        """由 DataSource 回调更新最新指标。"""
        self._latest_snapshot = snapshot

    def get_metrics_snapshot(self) -> MetricsSnapshot:
        if self._latest_snapshot is not None:
            return self._latest_snapshot
        # fallback: 返回零值快照
        return MetricsSnapshot(
            node_id=self.id, oee=0.0, throughput=0.0,
            utilization=0.0, defect_rate=0.0, wip=0, cycle_time=self.standard_cycle_time,
        )

    def find_bottleneck(self) -> Bottleneck | None:
        """工位自身瓶颈判定由 IBottleneckDetectionStrategy 完成。
        此处返回 None，瓶颈检测由策略层统一处理。
        """
        return None

    def is_bottleneck(self) -> bool:
        return False

    # —— 树操作（叶子节点不支持） ——

    def get_children(self) -> list["ProductionNode"]:
        return []

    def add_child(self, node: "ProductionNode") -> None:
        raise TypeError(f"WorkStationNode '{self.id}' is a leaf node, cannot add children")

    def remove_child(self, node_id: str) -> None:
        raise TypeError(f"WorkStationNode '{self.id}' is a leaf node, cannot remove children")

    def find_node(self, node_id: str) -> "ProductionNode | None":
        return self if self.id == node_id else None

"""数据源抽象基类 —— Adapter 模式。

DataSource 抽象了数据来源，可以是:
- ProductionSimulator（MVP 模拟器）
- MES/SCADA 系统（真实生产环境）
- 测试夹具
"""

from abc import ABC, abstractmethod

from domain.value_objects.metrics_snapshot import MetricsSnapshot


class DataSource(ABC):
    """数据源抽象基类。

    MonitorAgent.perceive() 通过此接口拉取工位指标数据。
    具体实现负责数据的产生或适配。
    """

    def __init__(self, name: str = ""):
        self.name = name

    @abstractmethod
    async def get_latest_metrics(self, node_id: str) -> MetricsSnapshot:
        """获取指定工位的最新指标快照。"""
        ...

    @abstractmethod
    async def get_all_metrics(self) -> dict[str, MetricsSnapshot]:
        """获取所有监控节点的最新指标。"""
        ...

    @abstractmethod
    async def get_historical_metrics(
        self, node_id: str, limit: int = 100
    ) -> list[MetricsSnapshot]:
        """获取指定工位的历史指标序列。"""
        ...

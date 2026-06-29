"""调度策略接口 —— Strategy 模式。"""

from abc import ABC, abstractmethod


class ISchedulingStrategy(ABC):
    """排程策略抽象接口。

    所有排程算法实现此接口，通过配置切换。
    """

    def __init__(self, name: str, display_name: str = ""):
        self.name = name
        self.display_name = display_name or name

    @abstractmethod
    def schedule(self, orders: list, stations: list[dict]) -> list[dict]:
        """计算排程方案。

        Args:
            orders: 待排产订单列表
            stations: 可用工位列表 [{"id": "ST-01", "cycle_time": 25}, ...]
        Returns:
            tasks: [{"taskId": str, "orderId": str, "stationId": str,
                     "plannedStart": datetime, "plannedEnd": datetime, ...}, ...]
        """
        ...

    @abstractmethod
    def evaluate_quality(self, tasks: list[dict]) -> dict:
        """评估排程质量。

        Returns:
            {"on_time_rate": float, "load_balance": float, "total_makespan": float, "score": float}
        """
        ...

"""StrategyRegistry —— 策略注册表（Strategy 模式的核心管理组件）。

这是让策略模式"可演示"的关键基础设施：
- 所有策略统一注册、按名检索
- 运行时切换活跃策略（无需重启）
- 支持策略对比（同一数据跑多个策略）

对比 AI 适配器的 /ai/switch + /ai/compare，
策略层现在有了 /strategy/bottleneck/switch + /strategy/scheduling/switch + /strategy/compare
"""

import logging
from typing import TypeVar

from strategies.bottleneck.base import IBottleneckDetectionStrategy
from strategies.scheduling.base import ISchedulingStrategy

logger = logging.getLogger(__name__)

B = TypeVar("B", bound=IBottleneckDetectionStrategy)
S = TypeVar("S", bound=ISchedulingStrategy)


class StrategyRegistry:
    """策略注册表 —— 管理瓶颈检测和调度策略。

    使用示例:
        registry = StrategyRegistry()
        registry.register_bottleneck(ThroughputDetector())
        registry.register_scheduling(FIFOSchedulingStrategy())
        registry.set_active_bottleneck("throughput-detector")

        # 运行时切换
        registry.set_active_scheduling("priority")

        # 获取当前活跃策略
        detector = registry.get_active_bottleneck()
        scheduler = registry.get_active_scheduling()
    """

    def __init__(self):
        self._bottleneck_strategies: dict[str, IBottleneckDetectionStrategy] = {}
        self._scheduling_strategies: dict[str, ISchedulingStrategy] = {}
        self._active_bottleneck: str = ""
        self._active_scheduling: str = ""

    # ============================================================
    #  注册
    # ============================================================

    def register_bottleneck(self, strategy: IBottleneckDetectionStrategy) -> None:
        """注册瓶颈检测策略。"""
        self._bottleneck_strategies[strategy.name] = strategy
        if not self._active_bottleneck:
            self._active_bottleneck = strategy.name
        logger.info(
            "Registered bottleneck strategy: %s (%s)",
            strategy.name, strategy.display_name,
        )

    def register_scheduling(self, strategy: ISchedulingStrategy) -> None:
        """注册调度策略。"""
        self._scheduling_strategies[strategy.name] = strategy
        if not self._active_scheduling:
            self._active_scheduling = strategy.name
        logger.info(
            "Registered scheduling strategy: %s (%s)",
            strategy.name, strategy.display_name,
        )

    # ============================================================
    #  切换（运行时热切换 — 演示核心）
    # ============================================================

    def set_active_bottleneck(self, name: str) -> IBottleneckDetectionStrategy:
        """切换活跃瓶颈检测策略。

        Raises:
            ValueError: 策略名不存在
        """
        if name not in self._bottleneck_strategies:
            available = list(self._bottleneck_strategies.keys())
            raise ValueError(
                f"Unknown bottleneck strategy '{name}'. Available: {available}"
            )
        old = self._active_bottleneck
        self._active_bottleneck = name
        logger.info(
            "Bottleneck strategy switched: %s → %s",
            old, name,
        )
        return self._bottleneck_strategies[name]

    def set_active_scheduling(self, name: str) -> ISchedulingStrategy:
        """切换活跃调度策略。

        Raises:
            ValueError: 策略名不存在
        """
        if name not in self._scheduling_strategies:
            available = list(self._scheduling_strategies.keys())
            raise ValueError(
                f"Unknown scheduling strategy '{name}'. Available: {available}"
            )
        old = self._active_scheduling
        self._active_scheduling = name
        logger.info(
            "Scheduling strategy switched: %s → %s",
            old, name,
        )
        return self._scheduling_strategies[name]

    # ============================================================
    #  获取
    # ============================================================

    def get_active_bottleneck(self) -> IBottleneckDetectionStrategy | None:
        """获取当前活跃的瓶颈检测策略。"""
        return self._bottleneck_strategies.get(self._active_bottleneck)

    def get_active_scheduling(self) -> ISchedulingStrategy | None:
        """获取当前活跃的调度策略。"""
        return self._scheduling_strategies.get(self._active_scheduling)

    def get_bottleneck(self, name: str) -> IBottleneckDetectionStrategy | None:
        """按名获取瓶颈检测策略。"""
        return self._bottleneck_strategies.get(name)

    def get_scheduling(self, name: str) -> ISchedulingStrategy | None:
        """按名获取调度策略。"""
        return self._scheduling_strategies.get(name)

    # ============================================================
    #  列表
    # ============================================================

    def list_bottleneck_strategies(self) -> list[dict]:
        """列出所有瓶颈检测策略及其状态。"""
        return [
            {
                "name": s.name,
                "display_name": s.display_name,
                "active": s.name == self._active_bottleneck,
            }
            for s in self._bottleneck_strategies.values()
        ]

    def list_scheduling_strategies(self) -> list[dict]:
        """列出所有调度策略及其状态。"""
        return [
            {
                "name": s.name,
                "display_name": s.display_name,
                "active": s.name == self._active_scheduling,
            }
            for s in self._scheduling_strategies.values()
        ]

    def get_status(self) -> dict:
        """获取策略系统完整状态。"""
        return {
            "bottleneck": {
                "active": self._active_bottleneck,
                "available": self.list_bottleneck_strategies(),
            },
            "scheduling": {
                "active": self._active_scheduling,
                "available": self.list_scheduling_strategies(),
            },
        }

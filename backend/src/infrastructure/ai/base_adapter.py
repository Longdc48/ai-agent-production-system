"""AI Adapter 抽象基类 —— Adapter 模式核心。

所有 AI 后端（通义千问 / 文心 / Mock）必须实现此接口。
MVP 只定义接口，Phase 2 实现 MockAdapter 和 TongyiAdapter。
"""

from abc import ABC, abstractmethod


class AIAdapter(ABC):
    """AI 适配器抽象基类。

    定义 5 个核心方法，对应不同 Agent 的 AI 调用需求:
    - detect_anomaly: MonitorAgent 调用（异常检测）
    - recommend_optimization: OptimAgent 调用（优化建议）
    - optimize_schedule: ScheduleAgent 调用（排程优化）
    - analyze_metrics: 通用指标分析
    - chat: 通用扩展入口

    子类实现:
    - MockAdapter: 返回预设数据（MVP 默认）
    - TongyiAdapter: 阿里通义千问 API
    - WenxinAdapter: 百度文心 API
    """

    def __init__(self, name: str, model: str):
        self.name = name
        self.model = model

    @abstractmethod
    async def detect_anomaly(
        self,
        station_metrics: list,   # list[MetricsSnapshot]
        baseline,                 # MetricsBaseline
        trend_data: dict[str, list] | None = None,  # {node_id: [{oee, throughput, ...}, ...]}
    ) -> dict:
        """异常检测 —— MonitorAgent.analyze() 调用。

        Returns:
            dict: AnomalyReport（overallStatus + anomalies[] + summary）
        """
        ...

    @abstractmethod
    async def recommend_optimization(
        self,
        bottleneck,              # Bottleneck
        context: dict,
    ) -> dict:
        """优化建议 —— OptimAgent.analyze() 调用（Post-MVP）。"""
        ...

    @abstractmethod
    async def optimize_schedule(
        self,
        orders: list,
        lines: list,
        constraints: dict,
    ) -> dict:
        """排程优化 —— ScheduleAgent.analyze() 调用（Post-MVP）。"""
        ...

    @abstractmethod
    async def analyze_metrics(
        self,
        metrics: list,
        context: dict,
    ) -> dict:
        """通用指标分析。"""
        ...

    @abstractmethod
    async def chat(
        self,
        messages: list[dict],
        output_schema: dict | None = None,
    ) -> dict:
        """通用 LLM 调用入口。"""
        ...

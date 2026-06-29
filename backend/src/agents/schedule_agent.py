"""ScheduleAgent —— 任务调度 Agent（Phase 7 核心）。

继承 BaseAgent，实现 Template Method 的 4 个抽象槽位:
- perceive: 读取待排产订单 + 产线工位信息
- analyze: 调用 SchedulingStrategy.schedule() 或 AIAdapter.optimize_schedule()
- decide: 评估排程质量 + 生成摘要
- act: 发布 ScheduleChanged 事件 + 持久化任务

选题第三个 Agent：MonitorAgent（监控）→ OptimAgent（优化）→ ScheduleAgent（调度）
"""

import logging
from datetime import datetime, timezone

from agents.base_agent import BaseAgent
from agents.agent_context import AgentContext

logger = logging.getLogger(__name__)


class ScheduleAgent(BaseAgent):
    """任务调度 Agent。

    触发方式: CRON 定时（每 60s）或订阅 OptimizationProposed 事件（联动优化方案）。

    输出: ScheduleChanged 事件 → Dashboard 甘特图
    """

    def __init__(
        self,
        agent_id: str,
        scheduling_strategy,        # ISchedulingStrategy
        ai_adapter=None,            # AIAdapter（可选，AI 辅助排程）
        event_bus=None,
        order_store: list | None = None,  # 订单仓库
        timeout: float = 30.0,
    ):
        super().__init__(agent_id=agent_id, timeout=timeout)
        self._scheduling_strategy = scheduling_strategy
        self._ai_adapter = ai_adapter
        self._event_bus = event_bus
        self._order_store = order_store or []

    # ============================================================
    #  Phase 1: perceive — 读取订单 + 工位
    # ============================================================

    async def perceive(self, context: AgentContext) -> dict:
        """读取待排产订单和产线工位配置。

        Returns:
            {"orders": [Order, ...], "stations": [dict, ...]}
        """
        stations = context.metadata.get("stations", [])
        orders = list(self._order_store) if self._order_store else []

        # 如果没有订单，生成演示订单
        if not orders and stations:
            orders = self._generate_demo_orders(stations)

        logger.info(
            "[%s] Perceived: %d orders, %d stations",
            context.execution_id, len(orders), len(stations),
        )

        return {
            "orders": orders,
            "stations": stations,
            "trigger": context.trigger.value,
        }

    def _generate_demo_orders(self, stations: list[dict]) -> list:
        """生成演示订单（无真实订单数据时）。"""
        from domain.entities.order_and_task import Order, OrderStatus
        import uuid

        demo_products = [
            {"id": "PCB-A100", "name": "工控主板 PCB-A100"},
            {"id": "PCB-B200", "name": "电源模块 PCB-B200"},
        ]

        orders = []
        base_time = datetime.now(timezone.utc)
        for i, prod in enumerate(demo_products):
            order = Order(
                id=f"ORD-{uuid.uuid4().hex[:6].upper()}",
                product_id=prod["id"],
                product_name=prod["name"],
                quantity=10 + i * 5,
                deadline=base_time.replace(hour=base_time.hour + 2 + i),
                priority=i,  # 0=normal, 1=high
                status=OrderStatus.PENDING,
            )
            orders.append(order)

        return orders

    # ============================================================
    #  Phase 2: analyze — 执行排程计算
    # ============================================================

    async def analyze(self, data: dict) -> dict:
        """执行排程计算。

        优先使用 AIAdapter.optimize_schedule()，失败时降级为 FIFO 策略。
        """
        orders = data.get("orders", [])
        stations = data.get("stations", [])

        tasks: list[dict] = []
        scheduler_name = self._scheduling_strategy.display_name

        # 尝试 AI 排程
        if self._ai_adapter:
            try:
                result = await self._ai_adapter.optimize_schedule(
                    orders=[
                        {"id": getattr(o, "id", ""), "product_name": getattr(o, "product_name", ""),
                         "quantity": getattr(o, "quantity", 0)}
                        for o in orders
                    ],
                    lines=stations,
                    constraints={},
                )
                ai_tasks = result.get("schedule", [])
                if ai_tasks:
                    tasks = ai_tasks
                    scheduler_name = f"AI ({self._ai_adapter.model})"
                    logger.info("AI scheduling returned %d tasks", len(tasks))
            except Exception as exc:
                logger.warning("AI scheduling failed, using FIFO: %s", exc)

        # 降级为本地策略
        if not tasks:
            tasks = self._scheduling_strategy.schedule(orders, stations)
            logger.info("FIFO scheduling: %d tasks", len(tasks))

        return {
            "tasks": tasks,
            "orders": orders,
            "stations": stations,
            "scheduler": scheduler_name,
        }

    # ============================================================
    #  Phase 3: decide — 评估排程质量
    # ============================================================

    async def decide(self, analysis: dict) -> dict:
        """评估排程质量并生成决策摘要。"""
        tasks = analysis.get("tasks", [])
        orders = analysis.get("orders", [])

        quality = self._scheduling_strategy.evaluate_quality(tasks)

        summary = (
            f"排程完成: {len(tasks)} 个任务, {len(orders)} 个订单, "
            f"总工时 {quality.get('total_makespan_minutes', 0):.0f} 分钟, "
            f"负载均衡 {quality.get('load_balance', 0):.0%}"
        )

        logger.info("[ScheduleAgent] Decision: %s", summary)

        return {
            "severity": "info",
            "tasks": tasks,
            "orders": [{"id": getattr(o, "id", ""), "name": getattr(o, "product_name", ""),
                        "quantity": getattr(o, "quantity", 0)} for o in orders],
            "quality": quality,
            "summary": summary,
            "scheduler": analysis.get("scheduler", "FIFO"),
            "total_tasks": len(tasks),
            "total_orders": len(orders),
        }

    # ============================================================
    #  Phase 4: act — 发布排程事件
    # ============================================================

    async def act(self, decision: dict) -> dict:
        """发布 ScheduleChanged 事件。"""
        if self._event_bus is None:
            return {"published_events": 0}

        from domain.events.domain_events import ScheduleChanged

        event = ScheduleChanged(
            source=self.agent_id,
            severity="info",
            payload={
                "tasks": decision.get("tasks", []),
                "orders": decision.get("orders", []),
                "quality": decision.get("quality", {}),
                "summary": decision.get("summary", ""),
                "scheduler": decision.get("scheduler", "FIFO"),
                "totalTasks": decision.get("total_tasks", 0),
            },
        )
        await self._event_bus.publish(event)

        logger.info("[ScheduleAgent] Published ScheduleChanged: %d tasks", decision.get("total_tasks", 0))
        return {"published_events": 1}

    # ============================================================
    #  钩子
    # ============================================================

    async def reflect(self, decision: dict, result: dict) -> None:
        logger.info(
            "[%s] Scheduling complete: %d tasks, quality=%.2f",
            self.agent_id,
            decision.get("total_tasks", 0),
            decision.get("quality", {}).get("score", 0),
        )

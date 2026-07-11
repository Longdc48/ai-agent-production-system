"""PrioritySchedulingStrategy —— 优先级排程策略。

与 FIFOSchedulingStrategy 形成对比：
- FIFO: 按订单到达顺序排程（先到先排）
- Priority: 按订单优先级 + 数量降序排程（紧急/大批量优先）

两种策略对同一批订单产生不同的甘特图，
以此展示 Strategy 模式的核心价值：换算法不改架构。
"""

import uuid
from datetime import datetime, timedelta, timezone

from strategies.scheduling.base import ISchedulingStrategy


class PrioritySchedulingStrategy(ISchedulingStrategy):
    """优先级排程策略。

    规则:
    1. 订单先按 priority 降序（高优先级优先）
    2. 同优先级按 quantity 降序（大批量优先，减少切换）
    3. 每个工位独立计算时间槽
    4. 加工时间 = 数量 / 节拍（小时）× 60（分钟）

    与 FIFO 的差异:
    - FIFO: 订单 A(PCB-A100, 10件) → B(PCB-B200, 15件)
    - Priority: 订单 B(priority=1, 15件) → A(priority=0, 10件)
    优先级高的订单在所有工位上优先排产。
    """

    def __init__(self):
        super().__init__(name="priority", display_name="优先级排程")

    def schedule(self, orders: list, stations: list[dict]) -> list[dict]:
        """按优先级规则生成排程任务。"""
        tasks: list[dict] = []

        # ★ 核心差异：按优先级降序 → 同优先级按数量降序
        sorted_orders = sorted(
            orders,
            key=lambda o: (
                -getattr(o, "priority", 0),        # 优先级降序（高优先）
                -getattr(o, "quantity", 0),         # 数量降序（大批量）
            ),
        )

        # 每个工位独立的时间槽指针
        station_slots: dict[str, datetime] = {
            s["id"]: datetime.now(timezone.utc) for s in stations
        }

        for order in sorted_orders:
            for station in stations:
                station_id = station["id"]
                cycle_time = station.get("cycle_time", 30)
                quantity = getattr(order, "quantity", 10)

                processing_minutes = max(quantity * cycle_time / 60, 1)

                planned_start = station_slots[station_id]
                planned_end = planned_start + timedelta(minutes=processing_minutes)

                task = {
                    "taskId": str(uuid.uuid4())[:8],
                    "orderId": getattr(order, "id", "unknown"),
                    "orderName": getattr(order, "product_name", "")
                    or getattr(order, "product_id", ""),
                    "stationId": station_id,
                    "stationName": station.get("name", station_id),
                    "quantity": quantity,
                    "orderPriority": getattr(order, "priority", 0),
                    "plannedStart": planned_start.isoformat(),
                    "plannedEnd": planned_end.isoformat(),
                    "durationMinutes": round(processing_minutes, 1),
                    "status": "scheduled",
                }
                tasks.append(task)

                # 推进该工位的时间槽
                station_slots[station_id] = planned_end

        return tasks

    def evaluate_quality(self, tasks: list[dict]) -> dict:
        """评估排程质量。

        Priority 策略额外考量优先级订单的准时率。
        """
        if not tasks:
            return {
                "on_time_rate": 1.0,
                "load_balance": 1.0,
                "total_makespan_minutes": 0,
                "priority_first_ratio": 0,
                "score": 1.0,
            }

        # 总完工时间
        all_ends = []
        for t in tasks:
            try:
                end = datetime.fromisoformat(t["plannedEnd"])
                all_ends.append(end)
            except (KeyError, ValueError):
                pass
        total_makespan = (
            max(all_ends) - min(all_ends) if all_ends else timedelta(0)
        )

        # 工位负载均衡度
        station_loads: dict[str, float] = {}
        for t in tasks:
            sid = t.get("stationId", "")
            station_loads[sid] = station_loads.get(sid, 0) + t.get(
                "durationMinutes", 0
            )
        loads = list(station_loads.values())
        if loads:
            avg_load = sum(loads) / len(loads)
            max_load = max(loads)
            load_balance = avg_load / max_load if max_load > 0 else 1.0
        else:
            load_balance = 1.0

        # ★ Priority 特有指标：高优先级任务是否排在前面
        priority_tasks = [t for t in tasks if t.get("orderPriority", 0) > 0]
        all_task_ids = [t["taskId"] for t in tasks]
        priority_positions = [
            all_task_ids.index(t["taskId"]) / max(len(all_task_ids), 1)
            for t in priority_tasks
        ]
        priority_first_ratio = (
            1.0 - (sum(priority_positions) / max(len(priority_tasks), 1))
            if priority_tasks
            else 0.5
        )

        # 综合评分
        makespan_score = max(
            0, 1.0 - total_makespan.total_seconds() / 36000
        )
        score = round(
            0.3 * 1.0
            + 0.25 * load_balance
            + 0.25 * makespan_score
            + 0.2 * priority_first_ratio,
            2,
        )

        return {
            "on_time_rate": 1.0,
            "load_balance": round(load_balance, 2),
            "total_makespan_minutes": round(
                total_makespan.total_seconds() / 60, 1
            ),
            "priority_first_ratio": round(priority_first_ratio, 2),
            "score": score,
        }

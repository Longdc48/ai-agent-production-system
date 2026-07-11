"""FIFOSchedulingStrategy —— 先入先出排程策略（Phase 7）。

最简单的排程算法：按订单抵达顺序分配工位时间槽。
每个工位独立排程，根据节拍时间 + 订单数量计算加工时长。
"""

import uuid
from datetime import datetime, timedelta, timezone

from strategies.scheduling.base import ISchedulingStrategy


class FIFOSchedulingStrategy(ISchedulingStrategy):
    """先入先出排程策略。

    规则:
    1. 订单按创建时间排序（先到先排）
    2. 每个工位独立计算时间槽
    3. 加工时间 = 数量 / 节拍（小时）× 60（分钟）
    4. 每个工位的时间槽连续排列，后一个订单在前一个结束后开始

    这是最基础的排程算法，对应真实的"按单生产"模式。
    """

    def __init__(self):
        super().__init__(name="fifo", display_name="先入先出排程")

    def schedule(self, orders: list, stations: list[dict]) -> list[dict]:
        """按 FIFO 规则生成排程任务。"""
        tasks: list[dict] = []

        # 按创建时间排序
        sorted_orders = sorted(orders, key=lambda o: getattr(o, "created_at", datetime.now(timezone.utc)))

        # 每个工位独立的时间槽指针
        station_slots: dict[str, datetime] = {
            s["id"]: datetime.now(timezone.utc) for s in stations
        }

        for order in sorted_orders:
            for station in stations:
                station_id = station["id"]
                cycle_time = station.get("cycle_time", 30)  # 秒/件
                quantity = getattr(order, "quantity", 10)

                # 加工时间（分钟）= 数量 × 节拍 / 60
                processing_minutes = max(quantity * cycle_time / 60, 1)

                planned_start = station_slots[station_id]
                planned_end = planned_start + timedelta(minutes=processing_minutes)

                task = {
                    "taskId": str(uuid.uuid4())[:8],
                    "orderId": getattr(order, "id", "unknown"),
                    "orderName": getattr(order, "product_name", "") or getattr(order, "product_id", ""),
                    "stationId": station_id,
                    "stationName": station.get("name", station_id),
                    "quantity": quantity,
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
        """评估排程质量。"""
        if not tasks:
            return {
                "on_time_rate": 1.0,
                "load_balance": 1.0,
                "total_makespan_minutes": 0,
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
        total_makespan = max(all_ends) - min(all_ends) if all_ends else timedelta(0)

        # 工位负载均衡度
        station_loads: dict[str, float] = {}
        for t in tasks:
            sid = t.get("stationId", "")
            station_loads[sid] = station_loads.get(sid, 0) + t.get("durationMinutes", 0)
        loads = list(station_loads.values())
        if loads:
            avg_load = sum(loads) / len(loads)
            max_load = max(loads)
            load_balance = avg_load / max_load if max_load > 0 else 1.0
        else:
            load_balance = 1.0

        # 综合评分
        makespan_score = max(0, 1.0 - total_makespan.total_seconds() / 36000)  # 10h 归一化
        score = round(0.4 * 1.0 + 0.3 * load_balance + 0.3 * makespan_score, 2)

        return {
            "on_time_rate": 1.0,
            "load_balance": round(load_balance, 2),
            "total_makespan_minutes": round(total_makespan.total_seconds() / 60, 1),
            "score": score,
        }

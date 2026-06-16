"""MVP 领域实体 —— Order 和 Task。

Phase 1 仅定义数据类骨架，Post-MVP Phase 5-6 扩展完整字段和行为。
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum


class OrderStatus(str, Enum):
    PENDING = "pending"
    SCHEDULED = "scheduled"
    IN_PROGRESS = "in_progress"
    PAUSED = "paused"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    REJECTED = "rejected"


class TaskStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    PAUSED = "paused"
    COMPLETED = "completed"


@dataclass(kw_only=True)
class Order:
    """生产订单（Post-MVP 核心实体，Phase 1 骨架）。"""

    id: str
    product_id: str
    product_name: str = ""
    quantity: int
    deadline: datetime
    priority: int = 0              # 0=normal, 1=high, 2=urgent
    status: OrderStatus = OrderStatus.PENDING
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass(kw_only=True)
class Task:
    """生产任务 —— 排程后分配给具体工位的作业单元。"""

    id: str
    order_id: str
    station_id: str
    planned_start: datetime
    planned_end: datetime
    actual_start: datetime | None = None
    actual_end: datetime | None = None
    status: TaskStatus = TaskStatus.PENDING

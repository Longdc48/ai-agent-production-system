"""工位指标快照 —— 核心值对象，由 DataSource 产出，贯穿整个系统。"""

from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass(kw_only=True, frozen=True)
class MetricsSnapshot:
    """单个工位在某个时刻的指标快照（不可变值对象）。"""

    node_id: str
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    # —— 核心指标 ——
    oee: float              # 全局设备效率 (Overall Equipment Effectiveness), 0.0 ~ 1.0
    throughput: float       # 吞吐量 (件/小时)
    utilization: float      # 设备利用率, 0.0 ~ 1.0
    defect_rate: float      # 不良率, 0.0 ~ 1.0
    wip: int                # 在制品数量 (Work In Progress)
    cycle_time: float       # 实际循环时间 (秒/件)

    # —— 设备状态 ——
    machine_status: str = "running"   # running | idle | maintenance | down

    def __post_init__(self):
        """校验指标范围。"""
        if not 0.0 <= self.oee <= 1.0:
            raise ValueError(f"OEE must be in [0, 1], got {self.oee}")
        if not 0.0 <= self.utilization <= 1.0:
            raise ValueError(f"Utilization must be in [0, 1], got {self.utilization}")
        if not 0.0 <= self.defect_rate <= 1.0:
            raise ValueError(f"Defect rate must be in [0, 1], got {self.defect_rate}")

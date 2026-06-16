"""历史基线数据 —— 用于异常检测的对比基准。"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone


@dataclass(kw_only=True)
class MetricsBaseline:
    """过去 24 小时的指标统计基线。

    由 MetricsRecorder 从历史 MetricsSnapshot 中计算得出，
    作为 MonitorAgent.analyze() 的输入之一。
    """

    oee_mean: float
    oee_std: float
    throughput_mean: float
    defect_rate_p95: float           # 不良率 P95 上界
    computed_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    lookback_window: timedelta = field(default_factory=lambda: timedelta(hours=24))

    @classmethod
    def from_snapshots(
        cls,
        snapshots: list["MetricsSnapshot"],  # noqa: F821
    ) -> "MetricsBaseline":
        """从历史快照列表计算基线。"""
        if not snapshots:
            raise ValueError("Cannot compute baseline from empty snapshot list")

        import statistics

        oees = [s.oee for s in snapshots]
        throughputs = [s.throughput for s in snapshots]
        defect_rates = sorted(s.defect_rate for s in snapshots)

        n = len(defect_rates)
        p95_idx = int(n * 0.95)

        return cls(
            oee_mean=statistics.mean(oees),
            oee_std=statistics.stdev(oees) if len(oees) > 1 else 0.0,
            throughput_mean=statistics.mean(throughputs),
            defect_rate_p95=defect_rates[min(p95_idx, n - 1)],
        )

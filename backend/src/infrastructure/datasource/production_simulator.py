"""ProductionSimulator —— 产线数据模拟器（替代真实 MES/SCADA）。

Phase 2 核心组件，实现 DataSource 接口，每 tick_interval 秒生成
各工位的 MetricsSnapshot，并通过 EventBus 发布 MetricsCollected 事件。

支持的场景:
- normal-operation: 所有工位正常运行
- bottleneck-scenario: ST-02（高速贴片）成为瓶颈，OEE 和吞吐量下降
"""

import logging
import random
from datetime import datetime, timezone

from domain.value_objects.metrics_snapshot import MetricsSnapshot
from domain.events.domain_events import MetricsCollected
from infrastructure.datasource.base import DataSource
from infrastructure.persistence.in_memory_store import metrics_store
from infrastructure.config.config_engine import ConfigEngine

logger = logging.getLogger(__name__)


# ============================================================
#  场景定义
# ============================================================

SCENARIO_PROFILES = {
    "normal-operation": {
        "description": "所有工位正常运行",
        "station_overrides": {},
    },
    "bottleneck-scenario": {
        "description": "ST-02 (高速贴片) 性能持续下降，趋势恶化 → 模拟恢复 → 再次恶化",
        "drift": {
            "target_station": "ST-02",
            "oee_drop_per_tick": 0.015,
            "defect_rise_per_tick": 0.002,
            "cycle_length": 15,     # 15 tick 后触发模拟维护恢复
            "recovery_ticks": 5,    # 恢复持续 5 tick
        },
        "station_overrides": {
            "ST-02": {
                "oee_range": (0.82, 0.92),
                "throughput_factor": 0.85,
                "defect_rate_range": (0.01, 0.03),
            },
        },
    },
    "equipment-failure": {
        "description": "ST-03 (回流焊) 突发设备故障停机，30s 后逐步恢复",
        "station_overrides": {
            "ST-03": {
                "machine_status_override": "maintenance",
                "failure_probability": 0.30,
                "recovery_oee_range": (0.40, 0.65),
                "recovery_utilization": 0.50,
            },
        },
    },
}


# ============================================================
#  ProductionSimulator
# ============================================================

class ProductionSimulator(DataSource):
    """产线数据模拟器。

    每 tick() 调用生成一轮工位指标，写入 metrics_store 并发布事件。
    不依赖外部系统，使用随机数 + 场景配置生成合理的数据分布。
    """

    def __init__(
        self,
        config_engine: ConfigEngine,
        event_bus,  # EventBus（避免循环导入，不写类型注解）
        seed: int | None = None,
    ):
        super().__init__(name="ProductionSimulator")
        self._config = config_engine
        self._event_bus = event_bus

        # 工位配置
        self._station_configs: list[dict] = []
        self._load_station_configs()

        # 场景
        profile_name = config_engine.get("simulator", "profile", default="normal-operation")
        self._profile = SCENARIO_PROFILES.get(profile_name, SCENARIO_PROFILES["normal-operation"])
        logger.info("Simulator profile: %s — %s", profile_name, self._profile["description"])

        # 随机数生成器
        self._rng = random.Random(seed if seed is not None else config_engine.get("simulator", "seed", default=42))

        # 阈值配置
        self._thresholds = config_engine.get("monitor", "thresholds", default={})

        # 漂移追踪（趋势模拟）
        self._drift_config = self._profile.get("drift", {})
        self._tick_count = 0
        self._drift_factor = 0.0  # 0=无漂移, 1=最大恶化
        self._in_recovery = False

        # 趋势数据存储（最近 20 个周期）
        self._trend_history: dict[str, list[dict]] = {
            s["id"]: [] for s in self._station_configs
        }

    def _load_station_configs(self) -> None:
        """从配置加载工位定义。"""
        stations = self._config.get("factory", "stations", default=[])
        for st in stations:
            self._station_configs.append({
                "id": st.get("id", ""),
                "name": st.get("name", ""),
                "standard_cycle_time": st.get("standard_cycle_time", 30),
                "buffer_capacity": st.get("buffer_capacity", 10),
            })
        logger.info("Loaded %d stations from config", len(self._station_configs))

    # ============================================================
    #  tick() —— 由 APScheduler 定时调用
    # ============================================================

    async def tick(self) -> list[MetricsSnapshot]:
        """生成一轮工位指标数据。

        1. 更新漂移状态（瓶颈场景）
        2. 为每个工位生成 MetricsSnapshot
        3. 写入 metrics_store + trend_history
        4. 发布 MetricsCollected 事件
        返回生成的快照列表。
        """
        # —— 更新漂移 ——
        self._update_drift()

        snapshots: list[MetricsSnapshot] = []

        for st_cfg in self._station_configs:
            snapshot = self._generate_snapshot(st_cfg)
            snapshots.append(snapshot)

            # 写入全局指标存储
            metrics_store.save(snapshot.node_id, snapshot)
            metrics_store.append_history(snapshot.node_id, snapshot)

            # 记录趋势数据（最近 20 周期）
            trend_entry = {
                "oee": snapshot.oee, "throughput": snapshot.throughput,
                "defect_rate": snapshot.defect_rate, "wip": snapshot.wip,
                "utilization": snapshot.utilization, "status": snapshot.machine_status,
            }
            self._trend_history[snapshot.node_id].append(trend_entry)
            if len(self._trend_history[snapshot.node_id]) > 20:
                self._trend_history[snapshot.node_id] = self._trend_history[snapshot.node_id][-20:]

            # —— 为每个工位发布独立的 MetricsCollected 事件（包含完整指标） ——
            station_name = st_cfg.get("name", snapshot.node_id)
            await self._event_bus.publish(MetricsCollected(
                source="ProductionSimulator",
                payload={
                    "nodeId": snapshot.node_id,
                    "timestamp": snapshot.timestamp.isoformat(),
                    "oee": snapshot.oee,
                    "throughput": snapshot.throughput,
                    "utilization": snapshot.utilization,
                    "defectRate": snapshot.defect_rate,
                    "wip": snapshot.wip,
                    "summary": (
                        f"{station_name}({snapshot.node_id}) "
                        f"OEE={snapshot.oee:.1%} "
                        f"产量={snapshot.throughput:.0f}件/h "
                        f"不良率={snapshot.defect_rate:.2%}"
                    ),
                },
            ))

        logger.debug("Tick: %d snapshots published", len(snapshots))
        return snapshots

    def _generate_snapshot(self, st_cfg: dict) -> MetricsSnapshot:
        """为单个工位生成指标快照。"""
        station_id = st_cfg["id"]
        overrides = self._profile.get("station_overrides", {}).get(station_id, {})

        # —— 设备状态（必须在 OEE/utilization 之前确定） ——
        status_override = overrides.get("machine_status_override", None)
        failure_prob = overrides.get("failure_probability", 0)

        if status_override:
            machine_status = (
                status_override
                if self._rng.random() < failure_prob
                else "running"
            )
        else:
            status_roll = self._rng.random()
            if status_roll < 0.95:
                machine_status = "running"
            elif status_roll < 0.98:
                machine_status = "idle"
            else:
                machine_status = "maintenance"

        # OEE — 正常范围 0.85~0.98，场景可覆盖；故障时降级
        if machine_status == "maintenance" and "recovery_oee_range" in overrides:
            oee_range = overrides["recovery_oee_range"]
        else:
            oee_range = overrides.get("oee_range", (0.85, 0.98))
        oee = round(self._rng.uniform(*oee_range), 4)

        # —— 漂移修正（瓶颈场景：目标工位性能逐渐恶化） ——
        # 注意：defect_rate 和 throughput 需在漂移块之前先计算
        drift_target = self._drift_config.get("target_station", "")
        if station_id == drift_target and self._drift_factor > 0:
            oee_drop = self._drift_config.get("oee_drop_per_tick", 0.01)
            oee = max(0.35, oee - self._drift_factor * oee_drop * 15)

        # 利用率 — 正常范围 0.80~0.98
        if machine_status == "maintenance" and "recovery_utilization" in overrides:
            utilization = overrides["recovery_utilization"]
        else:
            utilization = round(self._rng.uniform(0.80, 0.98), 4)

        # 吞吐量 = 3600 / cycle_time * utilization * (1 - defect_rate)
        cycle_time = st_cfg["standard_cycle_time"]
        base_throughput = 3600 / cycle_time
        tf = overrides.get("throughput_factor", 1.0)
        throughput = round(base_throughput * utilization * tf, 1)

        # 不良率 正常范围 0.5%~2.5%
        dr_range = overrides.get("defect_rate_range", (0.005, 0.025))
        defect_rate = round(self._rng.uniform(*dr_range), 4)

        # —— 漂移修正：对目标工位的 defect_rate 和 throughput 施加偏移 ——
        if station_id == drift_target and self._drift_factor > 0:
            defect_extra = self._drift_config.get("defect_rise_per_tick", 0.002)
            defect_rate = min(0.12, defect_rate + self._drift_factor * defect_extra * 15)
            throughput = throughput * max(0.4, 1.0 - self._drift_factor * 0.5)

        # 在制品 WIP: buffer_capacity * 随机占用率
        buffer_capacity = st_cfg["buffer_capacity"]
        wip = self._rng.randint(0, buffer_capacity)

        return MetricsSnapshot(
            node_id=station_id,
            timestamp=datetime.now(timezone.utc),
            oee=oee,
            throughput=throughput,
            utilization=utilization,
            defect_rate=defect_rate,
            wip=wip,
            cycle_time=cycle_time,
            machine_status=machine_status,
        )

    # ============================================================
    #  漂移模拟（趋势生成）
    # ============================================================

    def _update_drift(self) -> None:
        """更新漂移因子，模拟自然的生产恶化-恢复周期。

        周期: degrade(15 ticks) → recovery(5 ticks) → degrade(15 ticks) → ...
        漂移因子: 0.0=无恶化, 1.0=最大恶化
        """
        if not self._drift_config:
            return

        self._tick_count += 1
        cycle_len = self._drift_config.get("cycle_length", 15)
        recovery_len = self._drift_config.get("recovery_ticks", 5)

        if self._in_recovery:
            # 恢复阶段：漂移因子递减
            self._drift_factor = max(0.0, self._drift_factor - 1.0 / recovery_len)
            if self._drift_factor <= 0.0:
                self._in_recovery = False
                self._tick_count = 0
        else:
            # 恶化阶段：漂移因子递增
            self._drift_factor = min(1.0, self._tick_count / cycle_len)
            if self._drift_factor >= 1.0:
                self._in_recovery = True
                self._tick_count = 0

    def _apply_drift(self, base_value: float, drift_sensitivity: float = 1.0) -> float:
        """对基础值施加漂移偏移。"""
        return max(0.0, base_value - self._drift_factor * drift_sensitivity * 0.3)

    def get_trend_data(self, station_id: str, cycles: int = 5) -> list[dict]:
        """获取指定工位最近 N 个周期的趋势数据。"""
        history = self._trend_history.get(station_id, [])
        return history[-cycles:]

    # ============================================================
    #  DataSource 接口实现
    # ============================================================

    async def get_latest_metrics(self, node_id: str) -> MetricsSnapshot:
        """获取指定工位的最新指标。"""
        snapshot = metrics_store.get_by_id(node_id)
        if snapshot is None:
            # 如果还没有数据，返回零值快照
            st_cfg = next(
                (s for s in self._station_configs if s["id"] == node_id),
                None,
            )
            cycle_time = st_cfg["standard_cycle_time"] if st_cfg else 0.0
            return MetricsSnapshot(
                node_id=node_id,
                oee=0.0, throughput=0.0, utilization=0.0,
                defect_rate=0.0, wip=0, cycle_time=cycle_time,
            )
        return snapshot

    async def get_all_metrics(self) -> dict[str, MetricsSnapshot]:
        """获取所有工位的最新指标。"""
        result: dict[str, MetricsSnapshot] = {}
        for st_cfg in self._station_configs:
            node_id = st_cfg["id"]
            snapshot = await self.get_latest_metrics(node_id)
            result[node_id] = snapshot
        return result

    async def get_historical_metrics(
        self, node_id: str, limit: int = 100
    ) -> list[MetricsSnapshot]:
        """获取指定工位的历史指标序列。"""
        return metrics_store.get_history(node_id, limit=limit)

    # ============================================================
    #  辅助
    # ============================================================

    @property
    def station_count(self) -> int:
        return len(self._station_configs)

    @property
    def station_ids(self) -> list[str]:
        return [s["id"] for s in self._station_configs]

"""ProductionSimulator 单元测试。"""
import pytest
from unittest.mock import MagicMock

from infrastructure.datasource.production_simulator import ProductionSimulator
from infrastructure.config.config_engine import ConfigEngine
from infrastructure.event_bus.event_bus import EventBus


@pytest.fixture
def config_engine():
    cfg = ConfigEngine()
    cfg.load("../config/demo_config.yaml")
    return cfg


@pytest.fixture
def event_bus():
    return EventBus()


@pytest.fixture
def simulator(config_engine, event_bus):
    # 清理全局 store 避免测试间污染
    from infrastructure.persistence.in_memory_store import metrics_store
    metrics_store.clear()

    return ProductionSimulator(
        config_engine=config_engine,
        event_bus=event_bus,
        seed=42,  # 固定种子，保证测试可重复
    )


class TestProductionSimulator:
    """测试模拟器核心功能。"""

    def test_station_count(self, simulator):
        """模拟器加载了 3 个工位。"""
        assert simulator.station_count == 3
        assert simulator.station_ids == ["ST-01", "ST-02", "ST-03"]

    @pytest.mark.asyncio
    async def test_tick_generates_snapshots(self, simulator, event_bus):
        """tick() 生成 3 个工位快照并发布事件。"""
        snapshots = await simulator.tick()
        assert len(snapshots) == 3
        assert all(s.node_id in ["ST-01", "ST-02", "ST-03"] for s in snapshots)

        # 验证事件已发布（每个工位一个事件）
        events = event_bus.get_events("MetricsCollected")
        assert len(events) == 3

    @pytest.mark.asyncio
    async def test_snapshot_values_in_range(self, simulator):
        """快照指标在合理范围内。"""
        snapshots = await simulator.tick()
        for s in snapshots:
            assert 0.0 <= s.oee <= 1.0
            assert 0.0 <= s.utilization <= 1.0
            assert 0.0 <= s.defect_rate <= 1.0
            assert s.throughput >= 0
            assert s.wip >= 0
            assert s.machine_status in ["running", "idle", "maintenance"]

    @pytest.mark.asyncio
    async def test_reproducible_with_seed(self, config_engine, event_bus):
        """固定种子产生相同的随机序列。"""
        sim1 = ProductionSimulator(config_engine=config_engine, event_bus=event_bus, seed=42)
        sim2 = ProductionSimulator(config_engine=config_engine, event_bus=event_bus, seed=42)

        s1 = await sim1.tick()
        s2 = await sim2.tick()

        for a, b in zip(s1, s2):
            assert a.oee == b.oee
            assert a.throughput == b.throughput

    @pytest.mark.asyncio
    async def test_different_seeds_produce_different_data(self, config_engine, event_bus):
        """不同种子产生不同的数据。"""
        sim1 = ProductionSimulator(config_engine=config_engine, event_bus=event_bus, seed=1)
        sim2 = ProductionSimulator(config_engine=config_engine, event_bus=event_bus, seed=999)

        s1 = await sim1.tick()
        s2 = await sim2.tick()

        # 至少有一个指标不同
        all_same = all(
            s1[i].oee == s2[i].oee and s1[i].throughput == s2[i].throughput
            for i in range(len(s1))
        )
        assert not all_same, "Different seeds should produce different values"

    @pytest.mark.asyncio
    async def test_bottleneck_scenario_st02_degraded(self, config_engine, event_bus):
        """瓶颈场景下 ST-02 性能明显下降。"""
        # 确认当前配置为 bottleneck-scenario
        profile = config_engine.get("simulator", "profile")
        sim = ProductionSimulator(config_engine=config_engine, event_bus=event_bus, seed=42)

        # 多次 tick 取平均
        oees = {"ST-01": [], "ST-02": [], "ST-03": []}
        for _ in range(20):
            snapshots = await sim.tick()
            for s in snapshots:
                oees[s.node_id].append(s.oee)

        avg_st02 = sum(oees["ST-02"]) / len(oees["ST-02"])
        avg_others = (
            sum(oees["ST-01"] + oees["ST-03"])
            / (len(oees["ST-01"]) + len(oees["ST-03"]))
        )

        # ST-02 的平均 OEE 应该显著低于其他工位
        assert avg_st02 < avg_others, (
            f"ST-02 OEE ({avg_st02:.3f}) should be lower than others ({avg_others:.3f})"
        )

    # —— DataSource 接口测试 ——

    @pytest.mark.asyncio
    async def test_get_latest_metrics_after_tick(self, simulator):
        """tick 后 get_latest_metrics 返回最新数据。"""
        await simulator.tick()
        snapshot = await simulator.get_latest_metrics("ST-01")
        assert snapshot is not None
        assert snapshot.oee > 0

    @pytest.mark.asyncio
    async def test_get_all_metrics(self, simulator):
        """get_all_metrics 返回所有工位数据。"""
        await simulator.tick()
        all_metrics = await simulator.get_all_metrics()
        assert len(all_metrics) == 3
        assert "ST-01" in all_metrics
        assert "ST-02" in all_metrics
        assert "ST-03" in all_metrics

    @pytest.mark.asyncio
    async def test_get_historical_metrics(self, simulator):
        """get_historical_metrics 返回历史序列。"""
        for _ in range(5):
            await simulator.tick()

        history = await simulator.get_historical_metrics("ST-01", limit=10)
        assert len(history) == 5, f"Expected 5 historical snapshots, got {len(history)}"

    @pytest.mark.asyncio
    async def test_get_latest_metrics_before_tick_returns_zero(self, simulator):
        """tick 前获取指标返回零值快照。"""
        # 清理 metrics_store
        from infrastructure.persistence.in_memory_store import metrics_store
        metrics_store.clear()

        snapshot = await simulator.get_latest_metrics("ST-01")
        assert snapshot.oee == 0.0
        assert snapshot.throughput == 0.0

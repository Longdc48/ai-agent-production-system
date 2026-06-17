"""MockAdapter 单元测试。"""
import pytest

from infrastructure.ai.mock_adapter import MockAdapter
from domain.value_objects.metrics_snapshot import MetricsSnapshot
from domain.metrics.baseline import MetricsBaseline


@pytest.fixture
def adapter():
    thresholds = {
        "oee_warn": 0.85,
        "oee_critical": 0.70,
        "defect_rate_warn": 0.02,
        "defect_rate_critical": 0.05,
        "wip_ratio_warn": 0.8,
    }
    return MockAdapter(thresholds=thresholds)


@pytest.fixture
def baseline():
    return MetricsBaseline(
        oee_mean=0.88,
        oee_std=0.05,
        throughput_mean=100.0,
        defect_rate_p95=0.03,
    )


def make_snapshot(node_id: str, **overrides) -> MetricsSnapshot:
    """快速构造测试用 MetricsSnapshot。"""
    defaults = {
        "node_id": node_id,
        "oee": 0.90,
        "throughput": 100.0,
        "utilization": 0.90,
        "defect_rate": 0.01,
        "wip": 3,
        "cycle_time": 30.0,
        "machine_status": "running",
    }
    defaults.update(overrides)
    return MetricsSnapshot(**defaults)


class TestMockAdapter:
    """测试 MockAdapter 异常检测逻辑。"""

    @pytest.mark.asyncio
    async def test_all_normal_no_anomalies(self, adapter, baseline):
        """所有指标正常时无告警。"""
        stations = [
            make_snapshot("ST-01", oee=0.92, throughput=120.0, defect_rate=0.01, wip=2),
            make_snapshot("ST-02", oee=0.90, throughput=115.0, defect_rate=0.015, wip=3),
        ]
        result = await adapter.detect_anomaly(stations, baseline)

        assert result["overall_status"] == "normal"
        assert len(result["anomalies"]) == 0
        assert result["station_count"] == 2

    @pytest.mark.asyncio
    async def test_oee_critical_anomaly(self, adapter, baseline):
        """OEE 低于临界阈值触发 critical 告警。"""
        stations = [
            make_snapshot("ST-01", oee=0.65),  # 低于 0.70 critical
        ]
        result = await adapter.detect_anomaly(stations, baseline)

        assert result["overall_status"] == "critical"
        assert len(result["anomalies"]) == 1
        anomaly = result["anomalies"][0]
        assert anomaly["severity"] == "critical"
        assert anomaly["metric"] == "OEE"

    @pytest.mark.asyncio
    async def test_oee_warn_anomaly(self, adapter, baseline):
        """OEE 介于 warn 和 critical 之间触发 warn 告警。"""
        stations = [
            make_snapshot("ST-01", oee=0.78),  # 低于 0.85 warn，高于 0.70 critical
        ]
        result = await adapter.detect_anomaly(stations, baseline)

        assert result["overall_status"] == "warn"
        assert len(result["anomalies"]) == 1
        anomaly = result["anomalies"][0]
        assert anomaly["severity"] == "warn"
        assert anomaly["metric"] == "OEE"

    @pytest.mark.asyncio
    async def test_defect_rate_critical(self, adapter, baseline):
        """不良率超过 critical 阈值触发 critical 告警。"""
        stations = [
            make_snapshot("ST-01", defect_rate=0.06),  # 超过 0.05 critical
        ]
        result = await adapter.detect_anomaly(stations, baseline)

        assert result["overall_status"] == "critical"
        assert len(result["anomalies"]) == 1
        anomaly = result["anomalies"][0]
        assert anomaly["severity"] == "critical"
        assert anomaly["metric"] == "defect_rate"

    @pytest.mark.asyncio
    async def test_multiple_anomalies_highest_wins(self, adapter, baseline):
        """多个异常时 overall_status 取最高严重级别。"""
        stations = [
            make_snapshot("ST-01", oee=0.68, defect_rate=0.06),  # 2 critical
            make_snapshot("ST-02", oee=0.80),                     # 1 warn
        ]
        result = await adapter.detect_anomaly(stations, baseline)

        assert result["overall_status"] == "critical"
        assert len(result["anomalies"]) >= 2

    @pytest.mark.asyncio
    async def test_machine_maintenance_critical(self, adapter, baseline):
        """设备维护状态触发 critical 告警。"""
        stations = [
            make_snapshot("ST-01", machine_status="maintenance"),
        ]
        result = await adapter.detect_anomaly(stations, baseline)

        assert result["overall_status"] == "critical"
        assert result["anomalies"][0]["metric"] == "machine_status"

    @pytest.mark.asyncio
    async def test_machine_idle_warn(self, adapter, baseline):
        """设备空闲触发 warn 告警。"""
        stations = [
            make_snapshot("ST-01", machine_status="idle"),
        ]
        result = await adapter.detect_anomaly(stations, baseline)

        assert result["overall_status"] == "warn"
        assert result["anomalies"][0]["metric"] == "machine_status"

    @pytest.mark.asyncio
    async def test_summary_includes_counts(self, adapter, baseline):
        """摘要包含告警计数。"""
        stations = [
            make_snapshot("ST-01", oee=0.50, defect_rate=0.10),  # 2 critical
            make_snapshot("ST-02", oee=0.80),                     # 1 warn
        ]
        result = await adapter.detect_anomaly(stations, baseline)

        assert "critical" in result["summary"].lower() or "2" in result["summary"]

    @pytest.mark.asyncio
    async def test_post_mvp_methods_return_empty(self, adapter):
        """Post-MVP 方法返回占位结果。"""
        recs = await adapter.recommend_optimization(None, {})
        assert "recommendations" in recs

        sched = await adapter.optimize_schedule([], [], {})
        assert "schedule" in sched

        analysis = await adapter.analyze_metrics([], {})
        assert "analysis" in analysis

        chat = await adapter.chat([])
        assert "response" in chat

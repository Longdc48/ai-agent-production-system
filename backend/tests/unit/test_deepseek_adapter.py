"""DeepSeekAdapter 单元测试。"""
import pytest

from infrastructure.ai.deepseek_adapter import DeepSeekAdapter
from domain.value_objects.metrics_snapshot import MetricsSnapshot
from domain.metrics.baseline import MetricsBaseline


@pytest.fixture
def baseline():
    return MetricsBaseline(
        oee_mean=0.88, oee_std=0.05,
        throughput_mean=100.0, defect_rate_p95=0.03,
    )


def make_snapshot(node_id: str, **overrides) -> MetricsSnapshot:
    defaults = {
        "node_id": node_id, "oee": 0.90, "throughput": 100.0,
        "utilization": 0.90, "defect_rate": 0.01, "wip": 3,
        "cycle_time": 30.0, "machine_status": "running",
    }
    defaults.update(overrides)
    return MetricsSnapshot(**defaults)


class TestDeepSeekAdapter:
    """测试 DeepSeekAdapter 核心功能。"""

    def test_endpoint_configured(self):
        """验证 DeepSeek API 端点已配置。"""
        adapter = DeepSeekAdapter(api_key="sk-test")
        assert "api.deepseek.com" in adapter._endpoint
        assert adapter._default_model == "deepseek-chat"
        assert adapter._env_key_name == "DEEPSEEK_API_KEY"

    @pytest.mark.asyncio
    async def test_falls_back_without_api_key(self, baseline):
        """无 API Key 时降级为规则引擎。"""
        adapter = DeepSeekAdapter(api_key=None)
        stations = [make_snapshot("ST-01", oee=0.65)]
        result = await adapter.detect_anomaly(stations, baseline)

        assert result["overall_status"] == "critical"
        assert result["ai_analyzed"] is False
        assert "fallback" in result["ai_model"]

    @pytest.mark.asyncio
    async def test_normal_stations_no_alerts(self, baseline):
        """正常工位不产生告警。"""
        adapter = DeepSeekAdapter(api_key=None)
        stations = [make_snapshot("ST-01", oee=0.92)]
        result = await adapter.detect_anomaly(stations, baseline)

        assert result["overall_status"] == "normal"
        assert len(result["anomalies"]) == 0

    @pytest.mark.asyncio
    async def test_prompt_contains_stations(self):
        """Prompt 包含工位数据。"""
        adapter = DeepSeekAdapter(api_key=None)
        stations = [make_snapshot("ST-01", oee=0.88)]
        prompt = adapter._build_prompt(stations, None)
        assert "ST-01" in prompt
        assert "88.0%" in prompt or "88%" in prompt

    @pytest.mark.asyncio
    async def test_post_mvp_methods(self):
        """Post-MVP 方法返回占位结果。"""
        adapter = DeepSeekAdapter(api_key=None)
        assert "recommendations" in await adapter.recommend_optimization(None, {})
        assert "schedule" in await adapter.optimize_schedule([], [], {})
        assert "analysis" in await adapter.analyze_metrics([], {})

    @pytest.mark.asyncio
    async def test_ai_provider_field(self, baseline):
        """返回结果包含 ai_provider 标识。"""
        adapter = DeepSeekAdapter(api_key=None)
        stations = [make_snapshot("ST-01", oee=0.92)]
        result = await adapter.detect_anomaly(stations, baseline)
        assert "ai_provider" in result

"""TongyiAdapter 单元测试。"""
import pytest

from infrastructure.ai.tongyi_adapter import TongyiAdapter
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
        "node_id": node_id,
        "oee": 0.90, "throughput": 100.0, "utilization": 0.90,
        "defect_rate": 0.01, "wip": 3, "cycle_time": 30.0,
        "machine_status": "running",
    }
    defaults.update(overrides)
    return MetricsSnapshot(**defaults)


class TestTongyiAdapterFallback:
    """测试无 API Key 时的规则降级。"""

    @pytest.mark.asyncio
    async def test_falls_back_to_rules_without_api_key(self, baseline):
        """无 API Key 时降级为规则引擎。"""
        adapter = TongyiAdapter(api_key=None)
        stations = [
            make_snapshot("ST-01", oee=0.65),  # critical
        ]
        result = await adapter.detect_anomaly(stations, baseline)

        assert result["overall_status"] == "critical"
        assert result["ai_analyzed"] is False
        assert result["ai_model"] == "rule-engine (fallback)"
        assert len(result["anomalies"]) >= 1

    @pytest.mark.asyncio
    async def test_fallback_normal_stations(self, baseline):
        """正常工位降级引擎不产生告警。"""
        adapter = TongyiAdapter(api_key=None)
        stations = [
            make_snapshot("ST-01", oee=0.92),
            make_snapshot("ST-02", oee=0.90),
        ]
        result = await adapter.detect_anomaly(stations, baseline)

        assert result["overall_status"] == "normal"
        assert result["ai_analyzed"] is False
        assert len(result["anomalies"]) == 0

    @pytest.mark.asyncio
    async def test_fallback_with_empty_api_key_string(self, baseline):
        """空字符串 API Key 也降级。"""
        adapter = TongyiAdapter(api_key="")
        stations = [make_snapshot("ST-01")]
        result = await adapter.detect_anomaly(stations, baseline)

        assert result["ai_analyzed"] is False


class TestTongyiAdapterPrompt:
    """测试 Prompt 构造。"""

    def test_build_prompt_contains_station_ids(self):
        """Prompt 包含工位 ID。"""
        adapter = TongyiAdapter(api_key=None)
        stations = [
            make_snapshot("ST-01", oee=0.92),
            make_snapshot("ST-02", oee=0.88),
        ]
        prompt = adapter._build_prompt(stations, None)

        assert "ST-01" in prompt
        assert "ST-02" in prompt
        assert "92.0%" in prompt or "92%" in prompt
        assert "OEE" in prompt

    def test_build_prompt_contains_thresholds(self):
        """Prompt 包含告警阈值。"""
        adapter = TongyiAdapter(api_key=None, thresholds={
            "oee_warn": 0.85, "oee_critical": 0.70,
            "defect_rate_warn": 0.02, "defect_rate_critical": 0.05,
        })
        prompt = adapter._build_prompt([], None)

        assert "85%" in prompt or "0.85" in prompt
        assert "70%" in prompt or "0.70" in prompt


class TestTongyiAdapterParsing:
    """测试 LLM 响应解析。"""

    def test_parse_valid_json(self):
        """解析合法 JSON 响应。"""
        adapter = TongyiAdapter(api_key=None)
        content = '{"overall_status": "warn", "summary": "TEST", "anomalies": [{"station_id": "ST-01", "metric": "OEE", "severity": "warn", "value": 0.80, "threshold": 0.85, "message": "test"}]}'

        result = adapter._parse_llm_response(content, 3)
        assert result["overall_status"] == "warn"
        assert len(result["anomalies"]) == 1
        assert result["anomalies"][0]["station_id"] == "ST-01"

    def test_parse_json_in_markdown_block(self):
        """解析 Markdown 代码块中的 JSON。"""
        adapter = TongyiAdapter(api_key=None)
        content = '```json\n{"overall_status": "normal", "summary": "OK", "anomalies": []}\n```'

        result = adapter._parse_llm_response(content, 3)
        assert result["overall_status"] == "normal"
        assert result["anomalies"] == []

    def test_parse_invalid_json_raises(self):
        """非法 JSON 抛出异常。"""
        adapter = TongyiAdapter(api_key=None)
        content = "This is not JSON at all"

        with pytest.raises(ValueError, match="Failed to parse"):
            adapter._parse_llm_response(content, 3)


class TestTongyiAdapterPostMVP:
    """Post-MVP 方法测试。"""

    @pytest.mark.asyncio
    async def test_recommend_optimization_placeholder(self):
        adapter = TongyiAdapter(api_key=None)
        result = await adapter.recommend_optimization(None, {})
        assert "recommendations" in result

    @pytest.mark.asyncio
    async def test_optimize_schedule_placeholder(self):
        adapter = TongyiAdapter(api_key=None)
        result = await adapter.optimize_schedule([], [], {})
        assert "schedule" in result

    @pytest.mark.asyncio
    async def test_analyze_metrics_placeholder(self):
        adapter = TongyiAdapter(api_key=None)
        result = await adapter.analyze_metrics([], {})
        assert "analysis" in result

    @pytest.mark.asyncio
    async def test_chat_no_api_key(self):
        adapter = TongyiAdapter(api_key=None)
        result = await adapter.chat([{"role": "user", "content": "Hello"}])
        assert "无 API Key" in result["response"]

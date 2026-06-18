"""MonitorAgent 单元测试。"""
import pytest
from unittest.mock import AsyncMock, MagicMock

from agents.monitor_agent import MonitorAgent
from agents.agent_context import AgentContext, TriggerType
from domain.value_objects.metrics_snapshot import MetricsSnapshot
from domain.metrics.baseline import MetricsBaseline
from infrastructure.event_bus.event_bus import EventBus


@pytest.fixture
def mock_data_source():
    """Mock DataSource 返回预设工位指标。"""
    ds = AsyncMock()
    ds.get_all_metrics.return_value = {
        "ST-01": MetricsSnapshot(
            node_id="ST-01", oee=0.92, throughput=120.0,
            utilization=0.95, defect_rate=0.01, wip=2, cycle_time=25.0,
        ),
        "ST-02": MetricsSnapshot(
            node_id="ST-02", oee=0.60, throughput=65.0,
            utilization=0.70, defect_rate=0.06, wip=8, cycle_time=30.0,
        ),
        "ST-03": MetricsSnapshot(
            node_id="ST-03", oee=0.88, throughput=110.0,
            utilization=0.93, defect_rate=0.015, wip=3, cycle_time=28.0,
        ),
    }
    return ds


@pytest.fixture
def mock_ai_adapter():
    """Mock AIAdapter 返回预设异常报告。"""
    adapter = AsyncMock()
    adapter.detect_anomaly.return_value = {
        "overall_status": "warn",
        "anomalies": [
            {
                "station_id": "ST-02",
                "metric": "OEE",
                "value": 0.60,
                "threshold": 0.70,
                "severity": "critical",
                "message": "OEE=60.0% below critical 70%",
            },
        ],
        "summary": "1 critical alert",
        "station_count": 3,
    }
    return adapter


@pytest.fixture
def event_bus():
    return EventBus()


@pytest.fixture
def agent(mock_data_source, mock_ai_adapter, event_bus):
    return MonitorAgent(
        agent_id="monitor-test",
        data_source=mock_data_source,
        ai_adapter=mock_ai_adapter,
        event_bus=event_bus,
        cooldown_seconds=0,  # 测试中禁用冷却
    )


class TestMonitorAgent:
    """测试 MonitorAgent 生命周期。"""

    @pytest.mark.asyncio
    async def test_execute_completes_successfully(self, agent):
        """完整生命周期执行成功。"""
        context = AgentContext(
            agent_id="monitor-test",
            trigger=TriggerType.CRON,
            timeout=30.0,
        )
        result = await agent.execute(context)

        assert result.success
        assert result.error is None
        assert result.audit is not None

    @pytest.mark.asyncio
    async def test_perceive_returns_stations(self, agent):
        """perceive 拉取工位数据。"""
        context = AgentContext(agent_id="test", trigger=TriggerType.CRON)
        data = await agent.perceive(context)

        assert "stations" in data
        assert len(data["stations"]) == 3

    @pytest.mark.asyncio
    async def test_analyze_calls_ai_adapter(self, agent, mock_ai_adapter):
        """analyze 调用 AI 适配器。"""
        data = {"stations": [], "trigger": "cron"}
        result = await agent.analyze(data)

        mock_ai_adapter.detect_anomaly.assert_called_once()
        assert "anomaly_report" in result
        assert result["anomaly_report"]["overall_status"] == "warn"

    @pytest.mark.asyncio
    async def test_decide_generates_alerts(self, agent):
        """decide 将异常转换为告警决策。"""
        analysis = {
            "anomaly_report": {
                "overall_status": "critical",
                "anomalies": [
                    {
                        "station_id": "ST-02",
                        "metric": "OEE",
                        "severity": "critical",
                        "value": 0.60,
                        "threshold": 0.70,
                        "message": "OEE critical",
                    },
                ],
                "summary": "1 critical",
            },
            "bottlenecks": [],
            "total_stations": 3,
        }

        decision = await agent.decide(analysis)
        assert decision["severity"] == "critical"
        assert decision["alert_count"] == 1
        assert len(decision["alerts"]) == 1

    @pytest.mark.asyncio
    async def test_act_publishes_events(self, agent, event_bus):
        """act 通过 EventBus 发布事件。"""
        decision = {
            "severity": "warn",
            "alerts": [
                {
                    "stationId": "ST-02",
                    "metric": "OEE",
                    "severity": "warn",
                    "value": 0.78,
                    "threshold": 0.85,
                    "message": "OEE warn",
                },
            ],
            "bottlenecks": [],
            "total_stations": 3,
            "alert_count": 1,
            "summary": "test",
        }

        result = await agent.act(decision)
        assert result["published_events"] == 1
        assert len(event_bus.get_events("AnomalyDetected")) == 1

    @pytest.mark.asyncio
    async def test_act_publishes_bottleneck_events(self, agent, event_bus):
        """act 发布 BottleneckDetected 事件（Phase 3）。"""
        decision = {
            "severity": "normal",
            "alerts": [],
            "bottlenecks": [
                {
                    "node_id": "ST-02",
                    "node_name": "ST-02",
                    "severity": 0.42,
                    "cause": "throughput low",
                },
            ],
            "total_stations": 3,
            "alert_count": 0,
            "summary": "test",
        }

        result = await agent.act(decision)
        assert result["published_events"] == 1  # only bottleneck event
        assert len(event_bus.get_events("BottleneckDetected")) == 1
        assert len(event_bus.get_events("AnomalyDetected")) == 0

    @pytest.mark.asyncio
    async def test_act_no_event_bus_handled_gracefully(self, mock_data_source, mock_ai_adapter):
        """无 EventBus 时优雅降级。"""
        agent_no_bus = MonitorAgent(
            agent_id="test-no-bus",
            data_source=mock_data_source,
            ai_adapter=mock_ai_adapter,
            event_bus=None,
        )

        decision = {
            "severity": "normal",
            "alerts": [
                {"stationId": "ST-01", "metric": "OEE", "severity": "info",
                 "value": 0.90, "threshold": 0.85, "message": "test"},
            ],
            "bottlenecks": [],
            "total_stations": 3,
            "alert_count": 1,
            "summary": "test",
        }

        result = await agent_no_bus.act(decision)
        assert result["published_events"] == 0

    @pytest.mark.asyncio
    async def test_cooldown_prevents_duplicate_alerts(self, mock_data_source, mock_ai_adapter, event_bus):
        """冷却机制防止短时间内重复告警。"""
        agent_with_cooldown = MonitorAgent(
            agent_id="monitor-cooldown",
            data_source=mock_data_source,
            ai_adapter=mock_ai_adapter,
            event_bus=event_bus,
            cooldown_seconds=900,  # 15 分钟冷却
        )

        # 第一次执行
        analysis = {
            "anomaly_report": {
                "overall_status": "warn",
                "anomalies": [
                    {
                        "station_id": "ST-02",
                        "metric": "OEE",
                        "severity": "warn",
                        "value": 0.78,
                        "threshold": 0.85,
                        "message": "OEE warn",
                    },
                ],
                "summary": "1 warning",
            },
            "bottlenecks": [],
            "total_stations": 3,
        }

        decision1 = await agent_with_cooldown.decide(analysis)
        assert decision1["alert_count"] == 1

        # 第二次执行（相同告警应被冷却过滤）
        decision2 = await agent_with_cooldown.decide(analysis)
        assert decision2["alert_count"] == 0, "Duplicate alert should be suppressed by cooldown"

    @pytest.mark.asyncio
    async def test_audit_trail_in_result(self, agent):
        """执行结果包含审计追踪。"""
        context = AgentContext(agent_id="test", trigger=TriggerType.CRON)
        result = await agent.execute(context)

        assert result.audit is not None
        records = result.audit.to_dicts()
        phases = [r["phase"] for r in records]
        # 应包含 validate, perceive, analyze, decide, approval, act, reflect
        assert "perceive" in phases
        assert "analyze" in phases
        assert "decide" in phases
        assert "act" in phases

    @pytest.mark.asyncio
    async def test_decision_includes_bottleneck(self, agent):
        """决策中包含瓶颈信息。"""
        from strategies.bottleneck.throughput_detector import ThroughputDetector
        from domain.nodes.production_node import Bottleneck

        analysis = {
            "anomaly_report": {
                "overall_status": "normal",
                "anomalies": [],
                "summary": "All normal",
            },
            "bottlenecks": [
                Bottleneck(
                    node_id="ST-02",
                    node_name="ST-02",
                    severity=0.42,
                    cause="throughput low",
                ),
            ],
            "total_stations": 3,
        }

        decision = await agent.decide(analysis)
        assert len(decision["bottlenecks"]) == 1
        assert decision["bottlenecks"][0]["node_id"] == "ST-02"

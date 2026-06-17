"""ThroughputDetector 单元测试。"""
import pytest

from strategies.bottleneck.throughput_detector import ThroughputDetector
from domain.nodes.production_node import WorkStationNode, Bottleneck
from domain.value_objects.metrics_snapshot import MetricsSnapshot


def make_station(node_id: str, name: str, throughput: float = 100.0,
                 oee: float = 0.90, utilization: float = 0.90,
                 defect_rate: float = 0.01, wip: int = 3,
                 cycle_time: float = 30.0,
                 machine_status: str = "running") -> WorkStationNode:
    """构造附带指标快照的测试用工位节点。"""
    snapshot = MetricsSnapshot(
        node_id=node_id,
        oee=oee,
        throughput=throughput,
        utilization=utilization,
        defect_rate=defect_rate,
        wip=wip,
        cycle_time=cycle_time,
        machine_status=machine_status,
    )
    node = WorkStationNode(
        node_id=node_id,
        name=name,
        standard_cycle_time=cycle_time,
        buffer_capacity=10,
    )
    node.update_metrics(snapshot)
    return node


class TestThroughputDetector:
    """测试吞吐量瓶颈检测策略。"""

    def test_detects_single_bottleneck(self):
        """明显瓶颈被检测到。"""
        detector = ThroughputDetector(min_severity_threshold=0.05)
        nodes = [
            make_station("ST-01", "Station-1", throughput=100.0),
            make_station("ST-02", "Station-2", throughput=50.0),   # 瓶颈
            make_station("ST-03", "Station-3", throughput=95.0),
        ]

        results = detector.detect(nodes)
        assert len(results) >= 1

        # 瓶颈应该是 ST-02
        top = results[0]
        assert top.node_id == "ST-02"
        assert top.severity > 0.3  # (100-50)/100 = 0.5

    def test_no_bottleneck_when_all_equal(self):
        """所有工位吞吐量相同时不检测出瓶颈。"""
        detector = ThroughputDetector(min_severity_threshold=0.05)
        nodes = [
            make_station("ST-01", "Station-1", throughput=100.0),
            make_station("ST-02", "Station-2", throughput=100.0),
            make_station("ST-03", "Station-3", throughput=100.0),
        ]

        results = detector.detect(nodes)
        assert len(results) == 0

    def test_minor_difference_filtered(self):
        """微小差异被 min_severity_threshold 过滤。"""
        detector = ThroughputDetector(min_severity_threshold=0.05)
        nodes = [
            make_station("ST-01", "Station-1", throughput=100.0),
            make_station("ST-02", "Station-2", throughput=97.0),  # 仅 3% 差异
        ]

        results = detector.detect(nodes)
        assert len(results) == 0  # severity=0.03 < 0.05

    def test_empty_nodes_returns_empty(self):
        """空节点列表返回空结果。"""
        detector = ThroughputDetector()
        results = detector.detect([])
        assert results == []

    def test_zero_throughput_handled(self):
        """所有吞吐量为零时返回空结果。"""
        detector = ThroughputDetector()
        nodes = [
            make_station("ST-01", "S1", throughput=0.0),
            make_station("ST-02", "S2", throughput=0.0),
        ]

        results = detector.detect(nodes)
        assert results == []

    def test_rank_sorts_by_severity_desc(self):
        """rank() 按严重度降序排列。"""
        detector = ThroughputDetector()
        bottlenecks = [
            Bottleneck(node_id="A", node_name="A", severity=0.3, cause=""),
            Bottleneck(node_id="B", node_name="B", severity=0.5, cause=""),
            Bottleneck(node_id="C", node_name="C", severity=0.1, cause=""),
        ]

        ranked = detector.rank(bottlenecks)
        assert ranked[0].severity == 0.5
        assert ranked[1].severity == 0.3
        assert ranked[2].severity == 0.1

    def test_diagnose_cause_low_oee(self):
        """低 OEE 被诊断为根因。"""
        detector = ThroughputDetector()
        nodes = [
            make_station("ST-01", "S1", throughput=100.0, oee=0.90),
            make_station("ST-02", "S2", throughput=70.0, oee=0.60),  # 低 OEE
        ]

        results = detector.detect(nodes)
        top = results[0]
        assert "OEE" in top.cause

    def test_diagnose_cause_machine_status(self):
        """设备异常状态被诊断为根因。"""
        detector = ThroughputDetector()
        nodes = [
            make_station("ST-01", "S1", throughput=100.0),
            make_station("ST-02", "S2", throughput=70.0, machine_status="maintenance"),
        ]

        results = detector.detect(nodes)
        top = results[0]
        assert "设备状态异常" in top.cause

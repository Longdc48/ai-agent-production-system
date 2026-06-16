"""Composite 模式单元测试 —— 指标聚合正确性。

测试要点:
1. WorkStationNode 直接返回 DataSource 提供的指标
2. CompositeNode (LINE) throughput = min(子节点)
3. CompositeNode (WORKSHOP) throughput = sum(子节点)
4. OEE、defect_rate 聚合规则
5. 叶子节点拒绝添加子节点
6. find_node() 递归查找
"""

import pytest
from datetime import datetime, timezone

from domain.nodes.production_node import (
    NodeType, CompositeNode, WorkStationNode, Bottleneck,
)
from domain.value_objects.metrics_snapshot import MetricsSnapshot


def make_snapshot(node_id: str, oee=0.9, throughput=100.0, defect_rate=0.01, wip=5):
    return MetricsSnapshot(
        node_id=node_id, oee=oee, throughput=throughput,
        utilization=0.85, defect_rate=defect_rate, wip=wip, cycle_time=30.0,
    )


class TestWorkStationNode:
    """叶子节点测试。"""

    def test_returns_latest_snapshot(self):
        station = WorkStationNode("ST-01", "锡膏印刷", standard_cycle_time=25, buffer_capacity=10)
        snap = make_snapshot("ST-01", oee=0.95, throughput=120.0)
        station.update_metrics(snap)

        result = station.get_metrics_snapshot()
        assert result.oee == 0.95
        assert result.throughput == 120.0
        assert result.node_id == "ST-01"

    def test_returns_zero_snapshot_when_no_data(self):
        station = WorkStationNode("ST-01", "锡膏印刷", standard_cycle_time=25, buffer_capacity=10)
        result = station.get_metrics_snapshot()
        assert result.oee == 0.0
        assert result.throughput == 0.0

    def test_rejects_add_child(self):
        station = WorkStationNode("ST-01", "锡膏印刷", standard_cycle_time=25, buffer_capacity=10)
        child = WorkStationNode("ST-02", "贴片", standard_cycle_time=30, buffer_capacity=5)
        with pytest.raises(TypeError, match="leaf node"):
            station.add_child(child)

    def test_children_is_empty(self):
        station = WorkStationNode("ST-01", "锡膏印刷", standard_cycle_time=25, buffer_capacity=10)
        assert station.get_children() == []

    def test_find_node_self(self):
        station = WorkStationNode("ST-01", "锡膏印刷", standard_cycle_time=25, buffer_capacity=10)
        assert station.find_node("ST-01") is station
        assert station.find_node("NONEXIST") is None


class TestCompositeNode:
    """组合节点测试 —— 指标聚合。"""

    def test_line_throughput_is_min_of_children(self):
        """串联产线: throughput = min(子节点)"""
        line = CompositeNode("LINE-01", "SMT产线", NodeType.LINE)
        st1 = WorkStationNode("ST-01", "锡膏印刷", standard_cycle_time=25, buffer_capacity=10)
        st2 = WorkStationNode("ST-02", "贴片", standard_cycle_time=30, buffer_capacity=5)
        st3 = WorkStationNode("ST-03", "回流焊", standard_cycle_time=28, buffer_capacity=8)

        st1.update_metrics(make_snapshot("ST-01", throughput=120.0))
        st2.update_metrics(make_snapshot("ST-02", throughput=80.0))
        st3.update_metrics(make_snapshot("ST-03", throughput=100.0))

        line.add_child(st1)
        line.add_child(st2)
        line.add_child(st3)

        snap = line.get_metrics_snapshot()
        assert snap.throughput == 80.0  # min of (120, 80, 100)

    def test_workshop_throughput_is_sum_of_children(self):
        """车间/工厂: throughput = sum(子节点)"""
        workshop = CompositeNode("WS-01", "SMT车间", NodeType.WORKSHOP)
        line1 = CompositeNode("L1", "产线1", NodeType.LINE)
        line2 = CompositeNode("L2", "产线2", NodeType.LINE)

        st1 = WorkStationNode("ST-A", "工位A", standard_cycle_time=25, buffer_capacity=10)
        st2 = WorkStationNode("ST-B", "工位B", standard_cycle_time=30, buffer_capacity=5)
        st1.update_metrics(make_snapshot("ST-A", throughput=100.0))
        st2.update_metrics(make_snapshot("ST-B", throughput=80.0))
        line1.add_child(st1)
        line2.add_child(st2)
        workshop.add_child(line1)
        workshop.add_child(line2)

        snap = workshop.get_metrics_snapshot()
        # line1 throughput = min(100) = 100, line2 = min(80) = 80
        # workshop throughput = sum(100, 80) = 180
        assert snap.throughput == 180.0

    def test_oee_is_average(self):
        """OEE 简单平均。"""
        line = CompositeNode("LINE-01", "SMT产线", NodeType.LINE)
        st1 = WorkStationNode("ST-01", "A", standard_cycle_time=25, buffer_capacity=10)
        st2 = WorkStationNode("ST-02", "B", standard_cycle_time=30, buffer_capacity=5)
        st1.update_metrics(make_snapshot("ST-01", oee=0.90, throughput=100.0))
        st2.update_metrics(make_snapshot("ST-02", oee=0.80, throughput=100.0))
        line.add_child(st1)
        line.add_child(st2)

        snap = line.get_metrics_snapshot()
        assert snap.oee == pytest.approx(0.85)

    def test_defect_rate_weighted_by_throughput(self):
        """不良率按 throughput 加权平均。"""
        line = CompositeNode("LINE-01", "SMT产线", NodeType.LINE)
        st1 = WorkStationNode("ST-01", "A", standard_cycle_time=25, buffer_capacity=10)
        st2 = WorkStationNode("ST-02", "B", standard_cycle_time=30, buffer_capacity=5)
        st1.update_metrics(make_snapshot("ST-01", throughput=100.0, defect_rate=0.02))
        st2.update_metrics(make_snapshot("ST-02", throughput=200.0, defect_rate=0.05))
        line.add_child(st1)
        line.add_child(st2)

        snap = line.get_metrics_snapshot()
        # weighted = (100*0.02 + 200*0.05) / 300 = (2 + 10) / 300 = 0.04
        assert snap.defect_rate == pytest.approx(0.04)

    def test_wip_is_sum(self):
        """在制品 = sum。"""
        line = CompositeNode("LINE-01", "SMT产线", NodeType.LINE)
        st1 = WorkStationNode("ST-01", "A", standard_cycle_time=25, buffer_capacity=10)
        st2 = WorkStationNode("ST-02", "B", standard_cycle_time=30, buffer_capacity=5)
        st1.update_metrics(make_snapshot("ST-01", wip=3))
        st2.update_metrics(make_snapshot("ST-02", wip=7))
        line.add_child(st1)
        line.add_child(st2)

        snap = line.get_metrics_snapshot()
        assert snap.wip == 10

    def test_find_node_recursive(self):
        """递归查找任意层级节点。"""
        factory = CompositeNode("F-01", "工厂", NodeType.FACTORY)
        workshop = CompositeNode("WS-01", "车间", NodeType.WORKSHOP)
        line = CompositeNode("L-01", "产线", NodeType.LINE)
        station = WorkStationNode("ST-01", "工位", standard_cycle_time=25, buffer_capacity=10)

        line.add_child(station)
        workshop.add_child(line)
        factory.add_child(workshop)

        assert factory.find_node("ST-01") is station
        assert factory.find_node("L-01") is line
        assert factory.find_node("NONEXIST") is None

    def test_empty_composite_returns_zero_metrics(self):
        """空组合节点返回零值。"""
        line = CompositeNode("EMPTY", "空产线", NodeType.LINE)
        snap = line.get_metrics_snapshot()
        assert snap.throughput == 0.0
        assert snap.oee == 0.0
        assert snap.wip == 0

    def test_is_bottleneck_always_false(self):
        """组合节点自身不是瓶颈。"""
        line = CompositeNode("LINE-01", "产线", NodeType.LINE)
        assert line.is_bottleneck() is False

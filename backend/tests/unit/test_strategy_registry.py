"""测试 StrategyRegistry —— 策略模式的可演示基础设施。"""

from datetime import datetime, timezone

import pytest
from strategies.registry import StrategyRegistry
from strategies.bottleneck.throughput_detector import ThroughputDetector
from strategies.bottleneck.queue_length_detector import QueueLengthDetector
from strategies.bottleneck.utilization_detector import UtilizationDetector
from strategies.scheduling.fifo_strategy import FIFOSchedulingStrategy
from strategies.scheduling.priority_strategy import PrioritySchedulingStrategy

NOW = datetime.now(timezone.utc)


class TestStrategyRegistry:
    """StrategyRegistry 核心功能测试。"""

    @pytest.fixture
    def registry(self):
        reg = StrategyRegistry()
        reg.register_bottleneck(ThroughputDetector())
        reg.register_bottleneck(QueueLengthDetector())
        reg.register_bottleneck(UtilizationDetector())
        reg.register_scheduling(FIFOSchedulingStrategy())
        reg.register_scheduling(PrioritySchedulingStrategy())
        return reg

    def test_first_registered_is_default(self, registry):
        assert registry.get_active_bottleneck() is not None
        assert registry.get_active_scheduling() is not None

    def test_list_bottleneck_strategies(self, registry):
        strategies = registry.list_bottleneck_strategies()
        assert len(strategies) == 3
        names = [s["name"] for s in strategies]
        assert "throughput-detector" in names
        assert "queue-length-detector" in names
        assert "utilization-detector" in names
        # 第一个注册的是默认活跃
        active = [s for s in strategies if s["active"]]
        assert len(active) == 1

    def test_list_scheduling_strategies(self, registry):
        strategies = registry.list_scheduling_strategies()
        assert len(strategies) == 2
        names = [s["name"] for s in strategies]
        assert "fifo" in names
        assert "priority" in names

    def test_switch_bottleneck(self, registry):
        registry.set_active_bottleneck("queue-length-detector")
        active = registry.get_active_bottleneck()
        assert active.name == "queue-length-detector"
        assert active.display_name == "在制品积压检测器"

        status = registry.get_status()
        active_names = [
            s["name"] for s in status["bottleneck"]["available"] if s["active"]
        ]
        assert active_names == ["queue-length-detector"]

    def test_switch_scheduling(self, registry):
        registry.set_active_scheduling("priority")
        active = registry.get_active_scheduling()
        assert active.name == "priority"
        assert "优先级" in active.display_name

    def test_switch_unknown_strategy_raises(self, registry):
        with pytest.raises(ValueError, match="Unknown bottleneck strategy"):
            registry.set_active_bottleneck("nonexistent")

        with pytest.raises(ValueError, match="Unknown scheduling strategy"):
            registry.set_active_scheduling("nonexistent")

    def test_get_status(self, registry):
        status = registry.get_status()
        assert "bottleneck" in status
        assert "scheduling" in status
        assert status["bottleneck"]["active"] == "throughput-detector"
        assert status["scheduling"]["active"] == "fifo"

    def test_get_by_name(self, registry):
        strategy = registry.get_bottleneck("utilization-detector")
        assert strategy is not None
        assert "利用率" in strategy.display_name

        strategy = registry.get_scheduling("fifo")
        assert strategy is not None
        assert "先入先出" in strategy.display_name

    def test_get_nonexistent_returns_none(self, registry):
        assert registry.get_bottleneck("nope") is None
        assert registry.get_scheduling("nope") is None


class TestPrioritySchedulingStrategy:
    """PrioritySchedulingStrategy 核心逻辑测试。"""

    @pytest.fixture
    def strategy(self):
        return PrioritySchedulingStrategy()

    @pytest.fixture
    def stations(self):
        return [
            {"id": "ST-01", "name": "印刷", "cycle_time": 25},
            {"id": "ST-02", "name": "贴片", "cycle_time": 30},
        ]

    def test_priority_orders_first(self, strategy, stations):
        """高优先级订单应该排在前面。"""
        from domain.entities.order_and_task import Order, OrderStatus
        import uuid

        low_priority = Order(
            id=f"LOW-{uuid.uuid4().hex[:6]}",
            product_id="PCB-A100",
            product_name="工控主板",
            quantity=10,
            deadline=NOW.replace(hour=NOW.hour + 2),
            priority=0,
            status=OrderStatus.PENDING,
        )
        high_priority = Order(
            id=f"HIGH-{uuid.uuid4().hex[:6]}",
            product_id="PCB-B200",
            product_name="电源模块",
            quantity=15,
            deadline=NOW.replace(hour=NOW.hour + 1),
            priority=1,
            status=OrderStatus.PENDING,
        )

        tasks = strategy.schedule([low_priority, high_priority], stations)
        # 高优先级订单应先排（第一个工位的第一个任务是高优先级订单）
        first_task = tasks[0]
        assert first_task["orderId"] == high_priority.id

    def test_fifo_vs_priority_difference(self, stations):
        """FIFO 和 Priority 对同一批订单产生不同的首任务。"""
        from domain.entities.order_and_task import Order, OrderStatus
        import uuid

        order_a = Order(
            id="A001", product_id="X", product_name="产品A",
            quantity=10, deadline=NOW.replace(hour=NOW.hour + 2),
            priority=0, status=OrderStatus.PENDING,
        )
        order_b = Order(
            id="B002", product_id="Y", product_name="产品B",
            quantity=15, deadline=NOW.replace(hour=NOW.hour + 1),
            priority=1, status=OrderStatus.PENDING,
        )

        fifo = FIFOSchedulingStrategy()
        priority = PrioritySchedulingStrategy()

        fifo_tasks = fifo.schedule([order_a, order_b], stations)
        priority_tasks = priority.schedule([order_a, order_b], stations)

        # FIFO 按到达顺序：A 先
        assert fifo_tasks[0]["orderId"] == "A001"
        # Priority 按优先级：B 先
        assert priority_tasks[0]["orderId"] == "B002"

    def test_evaluate_quality(self, strategy, stations):
        from domain.entities.order_and_task import Order, OrderStatus

        order = Order(
            id="TEST001", product_id="X", product_name="产品",
            quantity=10, deadline=NOW.replace(hour=NOW.hour + 2),
            priority=0, status=OrderStatus.PENDING,
        )
        tasks = strategy.schedule([order], stations)
        quality = strategy.evaluate_quality(tasks)

        assert "score" in quality
        assert "load_balance" in quality
        assert "total_makespan_minutes" in quality
        assert "priority_first_ratio" in quality
        assert 0 <= quality["score"] <= 1

    def test_empty_tasks_returns_default(self, strategy):
        quality = strategy.evaluate_quality([])
        assert quality["score"] == 1.0
        assert quality["total_makespan_minutes"] == 0

"""FastAPI 应用工厂。

创建和配置 FastAPI 实例: CORS、路由注册、WebSocket、lifespan。
Phase 2: 在 lifespan 中启动 ProductionSimulator + MonitorAgent 调度。
"""

import asyncio
import logging
import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncGenerator

# Fix Windows GBK encoding issues
if sys.platform == "win32":
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from infrastructure.event_bus.event_bus import EventBus
from infrastructure.config.config_engine import ConfigEngine

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


# ============================================================
#  全局单例（应用级）
# ============================================================

# EventBus 全局实例 —— Agent、WebSocket、Dashboard 共享
event_bus = EventBus()

# ConfigEngine 单例
config_engine = ConfigEngine()


# ============================================================
#  Phase 2 组件（lifespan 中初始化）
# ============================================================

# 占位符，app.state 替代
_simulator = None
_monitor_agent = None
_optim_agent = None
_schedule_agent = None
_current_ai_adapter = None
_strategy_registry = None  # StrategyRegistry — 策略模式的可演示基础设施


# ============================================================
#  辅助函数
# ============================================================

def _build_nodes_from_snapshots(snapshots: list) -> list:
    """从 MetricsSnapshot 列表构造 WorkStationNode 列表。"""
    from domain.nodes.production_node import WorkStationNode

    nodes = []
    for s in snapshots:
        node = WorkStationNode(
            node_id=s.node_id,
            name=s.node_id,
            standard_cycle_time=s.cycle_time,
            buffer_capacity=10,
        )
        node.update_metrics(s)
        nodes.append(node)
    return nodes


# ============================================================
#  AI Adapter 工厂
# ============================================================

def _create_ai_adapter(config_engine: ConfigEngine, thresholds: dict):
    """根据 YAML 配置创建对应的 AI Adapter。"""
    adapter_type = config_engine.get("ai", "adapter", default="mock")
    timeout = config_engine.get("ai", "timeout", default=30)

    if adapter_type == "tongyi":
        from infrastructure.ai.tongyi_adapter import TongyiAdapter
        model = config_engine.get("ai", "adapters", "tongyi", "model", default="qwen-turbo")
        api_key = config_engine.get("ai", "api_key", default=None)
        logger.info("Using TongyiAdapter (model=%s)", model)
        return TongyiAdapter(
            api_key=api_key, model=model,
            thresholds=thresholds, timeout=timeout,
        )
    elif adapter_type == "deepseek":
        from infrastructure.ai.deepseek_adapter import DeepSeekAdapter
        model = config_engine.get("ai", "adapters", "deepseek", "model", default="deepseek-chat")
        api_key = config_engine.get("ai", "api_key", default=None)
        logger.info("Using DeepSeekAdapter (model=%s)", model)
        return DeepSeekAdapter(
            api_key=api_key, model=model,
            thresholds=thresholds, timeout=timeout,
        )
    else:
        from infrastructure.ai.mock_adapter import MockAdapter
        logger.info("Using MockAdapter (rule-based)")
        return MockAdapter(thresholds=thresholds)


# ============================================================
#  Lifespan
# ============================================================

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """应用生命周期管理。

    启动: 加载配置 → 初始化 Simulator/Agent → 启动 APScheduler
    关闭: 停止调度器、清理资源
    """
    global _simulator, _monitor_agent, _optim_agent, _schedule_agent

    # —— 启动阶段 ——
    logger.info("=" * 60)
    logger.info("Phase 2: 初始化 ProductionSimulator + MonitorAgent ...")
    logger.info("=" * 60)

    # 1. 加载配置
    config_path = Path(__file__).parent.parent.parent / "config" / "demo_config.yaml"
    config = config_engine.load(str(config_path))
    logger.info("Config loaded: factory=%s, profile=%s",
                config.get("factory", {}).get("name"),
                config.get("simulator", {}).get("profile"))

    # 2. 创建 ProductionSimulator
    from infrastructure.datasource.production_simulator import ProductionSimulator
    _simulator = ProductionSimulator(
        config_engine=config_engine,
        event_bus=event_bus,
    )
    logger.info("ProductionSimulator: %d stations — %s",
                _simulator.station_count, _simulator.station_ids)

    # 3. 创建 AI Adapter（根据配置选择 MockAdapter 或 TongyiAdapter）
    global _current_ai_adapter
    thresholds = config_engine.get("monitor", "thresholds", default={})
    ai_adapter = _create_ai_adapter(config_engine, thresholds)
    _current_ai_adapter = ai_adapter

    # 4. 创建多瓶颈检测策略 + 策略注册表（Strategy 模式可演示基础设施）
    from strategies.registry import StrategyRegistry
    from strategies.bottleneck.throughput_detector import ThroughputDetector
    from strategies.bottleneck.queue_length_detector import QueueLengthDetector
    from strategies.bottleneck.utilization_detector import UtilizationDetector
    from strategies.scheduling.fifo_strategy import FIFOSchedulingStrategy
    from strategies.scheduling.priority_strategy import PrioritySchedulingStrategy

    global _strategy_registry
    _strategy_registry = StrategyRegistry()

    # 注册 3 种瓶颈检测策略
    _strategy_registry.register_bottleneck(ThroughputDetector(min_severity_threshold=0.05))
    _strategy_registry.register_bottleneck(QueueLengthDetector(ratio_threshold=0.7))
    _strategy_registry.register_bottleneck(UtilizationDetector(utilization_threshold=0.90))

    # 注册 2 种调度策略（FIFO + Priority — 形成对比）
    _strategy_registry.register_scheduling(FIFOSchedulingStrategy())
    _strategy_registry.register_scheduling(PrioritySchedulingStrategy())

    # 默认使用吞吐量检测 + FIFO 调度
    bottleneck_detector = _strategy_registry.get_active_bottleneck()
    logger.info(
        "Strategy Registry: %d bottleneck + %d scheduling strategies",
        len(_strategy_registry.list_bottleneck_strategies()),
        len(_strategy_registry.list_scheduling_strategies()),
    )

    # 5. 创建 MonitorAgent
    cooldown = config_engine.get("monitor", "cooldown_seconds", default=900)
    from agents.monitor_agent import MonitorAgent
    _monitor_agent = MonitorAgent(
        agent_id="monitor-001",
        data_source=_simulator,
        ai_adapter=ai_adapter,
        bottleneck_strategy=bottleneck_detector,
        event_bus=event_bus,
        thresholds=thresholds,
        cooldown_seconds=cooldown,
        timeout=30.0,
    )
    logger.info("MonitorAgent: id=%s, adapter=%s, cooldown=%ds",
                _monitor_agent.agent_id, type(ai_adapter).__name__, cooldown)

    # 6. 创建 OptimAgent（Phase 6：流程优化）
    from agents.optim_agent import OptimAgent
    _optim_agent = OptimAgent(
        agent_id="optim-001",
        ai_adapter=ai_adapter,
        event_bus=event_bus,
        timeout=30.0,
    )
    logger.info("OptimAgent: id=%s, adapter=%s", _optim_agent.agent_id, type(ai_adapter).__name__)

    # 7. 创建 ScheduleAgent（Phase 7：任务调度）
    from agents.schedule_agent import ScheduleAgent
    _schedule_strategy = _strategy_registry.get_active_scheduling()
    _schedule_agent = ScheduleAgent(
        agent_id="sched-001",
        scheduling_strategy=_schedule_strategy,
        ai_adapter=ai_adapter,
        event_bus=event_bus,
        timeout=30.0,
    )
    logger.info("ScheduleAgent: id=%s, strategy=%s", _schedule_agent.agent_id, _schedule_strategy.display_name)

    # 6. 启动 APScheduler 定时任务
    from apscheduler.schedulers.asyncio import AsyncIOScheduler
    scheduler = AsyncIOScheduler()

    cron_expr = config_engine.get("monitor", "cron", default="*/30 * * * * *")
    # APScheduler cron 表达式: second minute hour day month day_of_week
    # 配置中的 "*/30 * * * * *" 需要映射到 APScheduler 格式
    # 简化处理: 使用 interval 方式，每 30 秒执行
    tick_interval = config_engine.get("simulator", "tick_interval", default=30)

    async def monitor_cycle():
        """定时监控周期: Simulator.tick() → MonitorAgent → OptimAgent（Phase 6）"""
        try:
            from agents.agent_context import AgentContext, TriggerType

            # Step 1: 生成模拟数据
            snapshots = await _simulator.tick()
            logger.debug("Simulator tick: %d snapshots", len(snapshots))

            # Step 2: MonitorAgent 执行认知循环
            context = AgentContext(
                agent_id="monitor-001",
                trigger=TriggerType.CRON,
                timeout=30.0,
            )
            result = await _monitor_agent.execute(context)
            logger.debug(
                "MonitorAgent: success=%s, alerts=%d, error=%s",
                result.success,
                result.decision.get("alert_count", 0),
                result.error,
            )

            # Step 3: OptimAgent 流程优化（Phase 6）
            # 当检测到瓶颈时，触发优化分析
            bottlenecks = result.decision.get("bottlenecks", [])
            if bottlenecks and _optim_agent:
                # 运行所有瓶颈检测策略（通过 StrategyRegistry 统一管理）
                all_bottlenecks = list(bottlenecks)
                try:
                    nodes = _build_nodes_from_snapshots(snapshots)
                    # ★ 遍历注册表中所有瓶颈策略（不再硬编码）
                    for strategy_info in _strategy_registry.list_bottleneck_strategies():
                        strategy = _strategy_registry.get_bottleneck(strategy_info["name"])
                        if strategy and not strategy_info["active"]:
                            # 非活跃策略也运行（用于全面检测）
                            extra = strategy.detect(nodes)
                            all_bottlenecks += extra
                except Exception as exc:
                    logger.debug("Extra bottleneck detection skipped: %s", exc)

                # 合并去重后取最严重的瓶颈
                unique_bns = {b.node_id: b for b in all_bottlenecks if hasattr(b, 'node_id')}
                sorted_bns = sorted(unique_bns.values(), key=lambda b: b.severity, reverse=True)

                if sorted_bns:
                    opt_ctx = AgentContext(
                        agent_id="optim-001",
                        trigger=TriggerType.EVENT,
                        timeout=30.0,
                        metadata={
                            "bottleneck": {
                                "node_id": sorted_bns[0].node_id,
                                "node_name": sorted_bns[0].node_name,
                                "severity": sorted_bns[0].severity,
                                "cause": sorted_bns[0].cause,
                            },
                            "stations": [
                                {"id": s.node_id, "oee": s.oee,
                                 "throughput": s.throughput}
                                for s in snapshots
                            ],
                        },
                    )
                    opt_result = await _optim_agent.execute(opt_ctx)
                    logger.debug(
                        "OptimAgent: success=%s, schemes=%d",
                        opt_result.success,
                        opt_result.decision.get("totalSchemes", 0),
                    )
        except Exception as exc:
            logger.exception("Monitor cycle failed: %s", exc)

    scheduler.add_job(
        monitor_cycle,
        "interval",
        seconds=tick_interval,
        id="monitor_cycle",
        replace_existing=True,
    )

    # Phase 7: 调度周期（每 60s 执行一次排程）
    async def schedule_cycle():
        """定时排程周期: ScheduleAgent.execute()"""
        try:
            from agents.agent_context import AgentContext, TriggerType

            # 获取工位配置用于排程
            station_configs = [
                {"id": s.node_id, "name": s.node_id, "cycle_time": s.cycle_time}
                for s in (await _simulator.get_all_metrics()).values()
            ]

            ctx = AgentContext(
                agent_id="sched-001",
                trigger=TriggerType.CRON,
                timeout=30.0,
                metadata={"stations": station_configs},
            )
            result = await _schedule_agent.execute(ctx)
            logger.debug(
                "ScheduleAgent: success=%s, tasks=%d",
                result.success,
                result.decision.get("total_tasks", 0),
            )
        except Exception as exc:
            logger.exception("Schedule cycle failed: %s", exc)

    scheduler.add_job(
        schedule_cycle,
        "interval",
        seconds=60,
        id="schedule_cycle",
        replace_existing=True,
    )
    scheduler.start()
    logger.info("APScheduler started: monitor=%ds, schedule=60s", tick_interval)

    # 立即执行第一次
    asyncio.create_task(monitor_cycle())
    asyncio.create_task(schedule_cycle())

    # 存储到 app.state
    app.state.simulator = _simulator
    app.state.monitor_agent = _monitor_agent
    app.state.scheduler = scheduler

    logger.info("Phase 2 pipeline: Simulator → MonitorAgent → EventBus → Dashboard")
    logger.info("App ready. Backend: http://localhost:8000")

    yield

    # —— 关闭阶段 ——
    logger.info("Shutting down...")
    if scheduler.running:
        scheduler.shutdown(wait=False)
    logger.info("App stopped.")


# ============================================================
#  应用工厂
# ============================================================

def create_app() -> FastAPI:
    """创建并配置 FastAPI 应用。"""
    app = FastAPI(
        title="AI Agent 工业生产优化系统",
        description="Phase 7 — ScheduleAgent + FIFO 排程 + 甘特图",
        version="0.7.0",
        lifespan=lifespan,
    )

    # CORS —— 允许前端开发服务器
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://localhost:3000"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 注入 event_bus 到 app.state
    app.state.event_bus = event_bus

    # —— 注册路由 ——
    @app.get("/health")
    async def health_check():
        """健康检查端点。"""
        sim_count = _simulator.station_count if _simulator else 0
        adapter_name = type(_current_ai_adapter).__name__ if _current_ai_adapter else "none"
        return {
            "status": "ok",
            "version": "0.3.0",
            "phase": "Phase 3",
            "stations": sim_count,
            "adapter": adapter_name,
            "profile": config_engine.get("simulator", "profile", default="unknown"),
            "events_published": len(event_bus.get_events()),
        }

    @app.post("/scenario/switch")
    async def switch_scenario(request: dict):
        """切换模拟场景（无需重启）。

        Body: {"profile": "normal-operation" | "bottleneck-scenario"}
        """
        from infrastructure.datasource.production_simulator import SCENARIO_PROFILES

        profile = request.get("profile", "")
        if profile not in SCENARIO_PROFILES:
            from fastapi.responses import JSONResponse
            return JSONResponse(
                status_code=400,
                content={
                    "error": f"Unknown profile '{profile}'",
                    "available": list(SCENARIO_PROFILES.keys()),
                },
            )

        # 更新配置缓存
        config_engine._config["simulator"]["profile"] = profile

        # 重建 Simulator（应用新场景）
        global _simulator
        from infrastructure.datasource.production_simulator import ProductionSimulator
        _simulator = ProductionSimulator(
            config_engine=config_engine,
            event_bus=event_bus,
        )
        # 更新 MonitorAgent 的 data_source
        _monitor_agent._data_source = _simulator

        desc = SCENARIO_PROFILES[profile]["description"]
        logger.info("Scenario switched to: %s — %s", profile, desc)
        return {
            "status": "switched",
            "profile": profile,
            "description": desc,
        }

    @app.get("/scenario/status")
    async def scenario_status():
        """获取当前场景和适配器状态。"""
        from infrastructure.datasource.production_simulator import SCENARIO_PROFILES

        profile = config_engine.get("simulator", "profile", default="normal-operation")
        adapter_name = type(_current_ai_adapter).__name__ if _current_ai_adapter else "none"
        adapter_model = getattr(_current_ai_adapter, "model", "") if _current_ai_adapter else ""
        return {
            "profile": profile,
            "description": SCENARIO_PROFILES.get(profile, {}).get("description", ""),
            "adapter": config_engine.get("ai", "adapter", default="mock"),
            "adapter_class": adapter_name,
            "model": adapter_model,
            "available_profiles": list(SCENARIO_PROFILES.keys()),
            "available_adapters": ["mock", "tongyi", "deepseek"],
        }

    @app.post("/ai/switch")
    async def switch_ai_model(request: dict):
        """实时切换 AI 模型（无需重启）。

        Body: {"adapter": "mock" | "tongyi" | "deepseek"}
        """
        global _current_ai_adapter

        target = request.get("adapter", "mock")
        if target not in ("mock", "tongyi", "deepseek"):
            from fastapi.responses import JSONResponse
            return JSONResponse(
                status_code=400,
                content={"error": f"Unknown adapter '{target}'", "available": ["mock", "tongyi", "deepseek"]},
            )

        # 更新配置缓存
        config_engine._config["ai"]["adapter"] = target

        # 创建新适配器
        thresholds = config_engine.get("monitor", "thresholds", default={})
        new_adapter = _create_ai_adapter(config_engine, thresholds)
        _current_ai_adapter = new_adapter

        # 更新 MonitorAgent
        if _monitor_agent:
            _monitor_agent._ai_adapter = new_adapter

        adapter_name = type(new_adapter).__name__
        logger.info("AI model switched to: %s (model=%s)", adapter_name, new_adapter.model)
        return {
            "status": "switched",
            "adapter": target,
            "adapter_class": adapter_name,
            "model": new_adapter.model,
        }

    @app.post("/ai/compare")
    async def compare_ai_models():
        """多模型对比分析 —— 同一条数据同时发给两个 LLM，返回对比报告。

        用于演示 Adapter 模式的多实现优势：
        同一个 AIAdapter 接口，不同后端得出各自的分析结论。
        """
        from infrastructure.ai.tongyi_adapter import TongyiAdapter
        from infrastructure.ai.deepseek_adapter import DeepSeekAdapter
        from infrastructure.ai.mock_adapter import MockAdapter
        from domain.metrics.baseline import MetricsBaseline
        import time

        # 获取最新指标
        if _simulator is None:
            return {"error": "Simulator not initialized"}

        all_metrics = await _simulator.get_all_metrics()
        stations = list(all_metrics.values())
        baseline = MetricsBaseline(
            oee_mean=0.88, oee_std=0.05,
            throughput_mean=100.0, defect_rate_p95=0.03,
        )

        thresholds = config_engine.get("monitor", "thresholds", default={})

        # 并行调用三个适配器
        results = {}
        adapters_to_test = {
            "mock": MockAdapter(thresholds=thresholds),
            "tongyi": TongyiAdapter(
                api_key=config_engine.get("ai", "api_key", default=None),
                model=config_engine.get("ai", "adapters", "tongyi", "model", default="qwen-turbo"),
                thresholds=thresholds,
            ),
            "deepseek": DeepSeekAdapter(
                api_key=config_engine.get("ai", "api_key", default=None),
                model=config_engine.get("ai", "adapters", "deepseek", "model", default="deepseek-chat"),
                thresholds=thresholds,
            ),
        }

        for name, adapter in adapters_to_test.items():
            t0 = time.monotonic()
            try:
                result = await adapter.detect_anomaly(stations, baseline)
            except Exception as exc:
                result = {"error": str(exc), "overall_status": "unknown"}
            elapsed = round((time.monotonic() - t0) * 1000, 1)
            results[name] = {
                "overall_status": result.get("overall_status", "unknown"),
                "anomaly_count": len(result.get("anomalies", [])),
                "summary": result.get("summary", ""),
                "ai_analyzed": result.get("ai_analyzed", False),
                "elapsed_ms": elapsed,
            }
            # 关闭 HTTP 客户端
            if hasattr(adapter, "close"):
                await adapter.close()

        return {
            "station_count": len(stations),
            "results": results,
        }

    # —— 策略管理端点（Strategy 模式可演示基础设施） ——

    @app.get("/strategy/status")
    async def strategy_status():
        """获取所有策略及其活跃状态。

        演示用途：Dashboard 展示当前使用的策略，支持下拉切换。
        """
        if _strategy_registry is None:
            return {"error": "Strategy registry not initialized"}
        return _strategy_registry.get_status()

    @app.post("/strategy/bottleneck/switch")
    async def switch_bottleneck_strategy(request: dict):
        """切换瓶颈检测策略（无需重启）。

        Body: {"strategy": "throughput-detector" | "queue-length-detector" | "utilization-detector"}

        演示用途：一键切换瓶颈检测算法，Dashboard 上的瓶颈卡片会随之变化。
        """
        if _strategy_registry is None:
            return {"error": "Strategy registry not initialized"}

        target = request.get("strategy", "")
        try:
            strategy = _strategy_registry.set_active_bottleneck(target)
            # 更新 MonitorAgent 使用的瓶颈策略
            if _monitor_agent:
                _monitor_agent._bottleneck_strategy = strategy

            return {
                "status": "switched",
                "strategy": target,
                "display_name": strategy.display_name,
                "available": [
                    s["name"] for s in _strategy_registry.list_bottleneck_strategies()
                ],
            }
        except ValueError as e:
            from fastapi.responses import JSONResponse
            return JSONResponse(status_code=400, content={"error": str(e)})

    @app.post("/strategy/scheduling/switch")
    async def switch_scheduling_strategy(request: dict):
        """切换调度策略（无需重启）。

        Body: {"strategy": "fifo" | "priority"}

        演示用途：一键在 FIFO 和优先级排程之间切换，
        甘特图的订单顺序会立即变化。
        """
        if _strategy_registry is None:
            return {"error": "Strategy registry not initialized"}

        target = request.get("strategy", "")
        try:
            strategy = _strategy_registry.set_active_scheduling(target)
            # 更新 ScheduleAgent 使用的调度策略
            if _schedule_agent:
                _schedule_agent._scheduling_strategy = strategy

            # 立即触发一次重新排程
            if _schedule_agent and _simulator:
                from agents.agent_context import AgentContext, TriggerType
                station_configs = [
                    {"id": s.node_id, "name": s.node_id, "cycle_time": s.cycle_time}
                    for s in (await _simulator.get_all_metrics()).values()
                ]
                ctx = AgentContext(
                    agent_id="sched-001",
                    trigger=TriggerType.EVENT,
                    timeout=30.0,
                    metadata={"stations": station_configs},
                )
                asyncio.create_task(_schedule_agent.execute(ctx))

            return {
                "status": "switched",
                "strategy": target,
                "display_name": strategy.display_name,
                "available": [
                    s["name"] for s in _strategy_registry.list_scheduling_strategies()
                ],
            }
        except ValueError as e:
            from fastapi.responses import JSONResponse
            return JSONResponse(status_code=400, content={"error": str(e)})

    @app.post("/strategy/compare")
    async def compare_strategies():
        """策略对比分析 —— 同一批数据跑所有策略，返回对比结果。

        演示用途：直观展示不同策略对同一批数据的输出差异。
        瓶颈检测：3 种策略各自找到的瓶颈
        调度排程：2 种策略各自的甘特图 + 质量评分
        """
        if _strategy_registry is None or _simulator is None:
            return {"error": "System not initialized"}

        import time

        all_metrics = await _simulator.get_all_metrics()
        stations = list(all_metrics.values())
        nodes = _build_nodes_from_snapshots(stations)

        # —— 瓶颈检测对比 ——
        bottleneck_comparison = {}
        for info in _strategy_registry.list_bottleneck_strategies():
            strategy = _strategy_registry.get_bottleneck(info["name"])
            if strategy is None:
                continue
            t0 = time.monotonic()
            try:
                results = strategy.detect(nodes)
            except Exception as exc:
                results = []
            elapsed = round((time.monotonic() - t0) * 1000, 1)
            bottleneck_comparison[info["name"]] = {
                "display_name": strategy.display_name,
                "bottleneck_count": len(results),
                "top_bottleneck": (
                    {
                        "node_id": results[0].node_id,
                        "node_name": results[0].node_name,
                        "severity": results[0].severity,
                        "cause": results[0].cause,
                    }
                    if results
                    else None
                ),
                "elapsed_ms": elapsed,
            }

        # —— 调度对比 ——
        from datetime import datetime as _dt, timezone as _tz
        from domain.entities.order_and_task import Order, OrderStatus
        import uuid as _uuid
        _now = _dt.now(_tz.utc)
        demo_orders = [
            Order(
                id=f"CMP-{_uuid.uuid4().hex[:6].upper()}",
                product_id="PCB-A100",
                product_name="工控主板 PCB-A100",
                quantity=10,
                deadline=_now.replace(hour=_now.hour + 2),
                priority=0,
                status=OrderStatus.PENDING,
            ),
            Order(
                id=f"CMP-{_uuid.uuid4().hex[:6].upper()}",
                product_id="PCB-B200",
                product_name="电源模块 PCB-B200",
                quantity=15,
                deadline=_now.replace(hour=_now.hour + 1),
                priority=1,
                status=OrderStatus.PENDING,
            ),
        ]

        station_configs = [
            {"id": s.node_id, "name": s.node_id, "cycle_time": s.cycle_time}
            for s in stations
        ]

        scheduling_comparison = {}
        for info in _strategy_registry.list_scheduling_strategies():
            strategy = _strategy_registry.get_scheduling(info["name"])
            if strategy is None:
                continue
            t0 = time.monotonic()
            try:
                tasks = strategy.schedule(demo_orders, station_configs)
                quality = strategy.evaluate_quality(tasks)
            except Exception as exc:
                tasks = []
                quality = {"error": str(exc)}
            elapsed = round((time.monotonic() - t0) * 1000, 1)
            scheduling_comparison[info["name"]] = {
                "display_name": strategy.display_name,
                "task_count": len(tasks),
                "quality": quality,
                "first_order": tasks[0]["orderId"] if tasks else None,
                "elapsed_ms": elapsed,
            }

        return {
            "station_count": len(stations),
            "bottleneck_comparison": bottleneck_comparison,
            "scheduling_comparison": scheduling_comparison,
        }

    # —— 事件日志端点（Observer 模式可演示基础设施） ——

    @app.get("/events/log")
    async def get_event_log(limit: int = 50, event_type: str | None = None):
        """获取事件总线中的历史事件。

        演示用途：展示观察者模式的完整事件链路，
        Dashboard 上的 EventFlowPanel 通过此端点获取初始事件列表，
        后续通过 WebSocket 实时增量更新。

        Query params:
            limit: 返回最近 N 条事件（默认 50）
            event_type: 按类型过滤（可选，如 "AnomalyDetected"）
        """
        events = event_bus.get_events(event_type=event_type, limit=limit)
        return {
            "total_published": len(event_bus._events_store),
            "events": [
                {
                    "event_id": e.event_id,
                    "event_type": e.event_type,
                    "source": e.source,
                    "severity": e.severity,
                    "occurred_at": e.occurred_at.isoformat(),
                    "summary": (
                        e.payload.get("summary", "")
                        or e.payload.get("stationName", "")
                        or e.payload.get("stationId", "")
                        or str(e.payload)[:80]
                    ),
                }
                for e in events
            ],
        }

    # —— WebSocket 端点 ——
    from fastapi import WebSocket, WebSocketDisconnect

    @app.websocket("/ws")
    async def websocket_endpoint(ws: WebSocket):
        """WebSocket 端点 —— 将 EventBus 事件桥接至前端。

        前端连接后，EventBus 发布事件时自动推送给匹配的前端客户端。
        """
        await ws.accept()
        logger.info("WebSocket client connected")

        async def forward_to_client(event):
            try:
                await ws.send_json({
                    "type": event.event_type,
                    "payload": {
                        "eventId": event.event_id,
                        "type": event.event_type,
                        "source": event.source,
                        "severity": event.severity,
                        "timestamp": event.occurred_at.isoformat(),
                        **event.payload,
                    },
                })
            except Exception:
                pass

        unsub = event_bus.subscribe("*", forward_to_client)

        try:
            while True:
                data = await ws.receive_text()
                logger.debug("WS message: %s", data)
        except WebSocketDisconnect:
            logger.info("WebSocket client disconnected")
        finally:
            unsub()

    return app

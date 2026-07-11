"""MonitorAgent —— 生产监控 Agent（Phase 2 核心）。

继承 BaseAgent，实现 Template Method 的 4 个抽象槽位:
- perceive: 从 DataSource 拉取最新工位指标
- analyze: 调用 MockAdapter 进行异常检测 + ThroughputDetector 瓶颈检测
- decide: 汇总分析结果，按严重度分级输出决策
- act: 通过 EventBus 发布 AnomalyDetected 事件，驱动 Dashboard 更新

设计特点:
- 仅需实现 4 个槽位方法（~100 行），生命周期由 BaseAgent 管理
- AI 调用通过 AIAdapter 接口解耦（MockAdapter / TongyiAdapter 任意切换）
- 输出事件驱动 EventBus → WebSocket → Dashboard 前端
"""

import logging
from datetime import datetime, timezone

from agents.base_agent import BaseAgent
from agents.agent_context import AgentContext

logger = logging.getLogger(__name__)


class MonitorAgent(BaseAgent):
    """生产监控 Agent。

    触发方式:
    - CRON: 每 30 秒由 APScheduler 触发（从配置读取）
    - EVENT: 订阅 MetricsCollected 事件触发

    输出:
    - AnomalyDetected 事件 (EventBus → WebSocket → Dashboard)
    """

    def __init__(
        self,
        agent_id: str,
        data_source,       # DataSource 接口
        ai_adapter,        # AIAdapter 接口
        bottleneck_strategy=None,  # IBottleneckDetectionStrategy（可选）
        event_bus=None,    # EventBus（可选，用于直接发布）
        thresholds: dict | None = None,
        cooldown_seconds: int = 900,
        timeout: float = 60.0,
    ):
        super().__init__(agent_id=agent_id, timeout=timeout)
        self._data_source = data_source
        self._ai_adapter = ai_adapter
        self._bottleneck_strategy = bottleneck_strategy
        self._event_bus = event_bus
        self._thresholds = thresholds or {}
        self._cooldown_seconds = cooldown_seconds
        # 简单冷却: { "ST-01:OEE": last_alert_timestamp }
        self._cooldowns: dict[str, datetime] = {}

    # ============================================================
    #  Phase 1: perceive —— 感知数据
    # ============================================================

    async def perceive(self, context: AgentContext) -> dict:
        """从 DataSource 拉取所有工位的最新指标。

        Returns:
            {"stations": [MetricsSnapshot, ...], "trigger": str, "timestamp": datetime}
        """
        all_metrics = await self._data_source.get_all_metrics()
        snapshots = list(all_metrics.values())

        logger.info(
            "[%s] Perceived %d station(s), trigger=%s",
            context.execution_id, len(snapshots), context.trigger.value,
        )

        return {
            "stations": snapshots,
            "trigger": context.trigger.value,
            "timestamp": datetime.now(timezone.utc),
        }

    # ============================================================
    #  Phase 2: analyze —— AI + 策略分析
    # ============================================================

    async def analyze(self, data: dict) -> dict:
        """调用 MockAdapter 异常检测 + 瓶颈检测。

        两个分析维度:
        1. MockAdapter.detect_anomaly() → 逐工位阈值检查
        2. ThroughputDetector.detect() → 吞吐量瓶颈识别

        Returns:
            {"anomaly_report": dict, "bottlenecks": [Bottleneck, ...], "warning": str}
        """
        stations = data.get("stations", [])

        # —— 维度 1: AI 适配器异常检测 ——
        # 构造简单基线（用当前值作为参考）
        from domain.metrics.baseline import MetricsBaseline
        baseline = MetricsBaseline(
            oee_mean=0.88,
            oee_std=0.05,
            throughput_mean=100.0,
            defect_rate_p95=0.03,
        )

        # 获取趋势数据
        trend_data: dict[str, list] = {}
        if hasattr(self._data_source, "get_trend_data"):
            for s in stations:
                trend_data[s.node_id] = self._data_source.get_trend_data(s.node_id, cycles=5)

        anomaly_report = await self._ai_adapter.detect_anomaly(
            stations, baseline, trend_data=trend_data if trend_data else None
        )

        # —— 维度 2: 瓶颈检测策略 ——
        bottlenecks: list = []
        if self._bottleneck_strategy is not None and stations:
            try:
                nodes = self._snapshots_to_nodes(stations)
                bottlenecks = self._bottleneck_strategy.detect(nodes)
            except Exception as exc:
                logger.warning("Bottleneck detection failed: %s", exc)

        # —— 维度 3: AI 优化建议（Phase 5） ——
        optimizations: list[dict] = []
        for bn in bottlenecks[:1]:  # 只为最严重的瓶颈生成建议
            try:
                opt = await self._ai_adapter.recommend_optimization(bn, {
                    "station_count": len(stations),
                    "all_metrics": [
                        {"id": s.node_id, "oee": s.oee, "throughput": s.throughput}
                        for s in stations
                    ],
                })
                if opt.get("recommendations"):
                    optimizations = opt["recommendations"]
            except Exception as exc:
                logger.warning("Optimization recommendation failed: %s", exc)

        return {
            "anomaly_report": anomaly_report,
            "bottlenecks": bottlenecks,
            "optimizations": optimizations,
            "total_stations": len(stations),
        }

    def _snapshots_to_nodes(self, snapshots: list) -> list:
        """将 MetricsSnapshot 列表转换为 WorkStationNode 列表（用于瓶颈检测）。"""
        from domain.nodes.production_node import WorkStationNode

        nodes = []
        for s in snapshots:
            node = WorkStationNode(
                node_id=s.node_id,
                name=s.node_id,           # 简化：用 ID 作为名称
                standard_cycle_time=s.cycle_time,
                buffer_capacity=10,       # 默认值，不影响检测
            )
            node.update_metrics(s)
            nodes.append(node)
        return nodes

    # ============================================================
    #  Phase 3: decide —— 决策分级
    # ============================================================

    async def decide(self, analysis: dict) -> dict:
        """汇总分析结果，生成告警决策。

        决策逻辑:
        - anomaly_report.anomalies 逐条评估严重度
        - 应用冷却机制（同一工位同一指标 15 分钟内不重复告警）
        - 瓶颈信息附带到决策中

        Returns:
            {"severity": str, "alerts": [AlertItem, ...], "summary": str,
             "bottlenecks": [...], "total_stations": int}
        """
        anomaly_report = analysis.get("anomaly_report", {})
        anomalies = anomaly_report.get("anomalies", [])
        bottlenecks = analysis.get("bottlenecks", [])

        alerts: list[dict] = []
        now = datetime.now(timezone.utc)

        for anomaly in anomalies:
            # 冷却检查
            cooldown_key = f"{anomaly.get('station_id')}:{anomaly.get('metric')}"
            last_alert = self._cooldowns.get(cooldown_key)
            if last_alert is not None:
                elapsed = (now - last_alert).total_seconds()
                if elapsed < self._cooldown_seconds:
                    logger.debug("Alert cooldown: %s (%.0fs ago)", cooldown_key, elapsed)
                    continue

            self._cooldowns[cooldown_key] = now
            alerts.append({
                "stationId": anomaly.get("station_id"),
                "metric": anomaly.get("metric"),
                "severity": anomaly.get("severity", "info"),
                "value": anomaly.get("value"),
                "threshold": anomaly.get("threshold"),
                "message": anomaly.get("message", ""),
            })

        # 确定整体严重级别
        has_critical = any(a["severity"] == "critical" for a in alerts)
        has_warn = any(a["severity"] == "warn" for a in alerts)
        overall_severity = "critical" if has_critical else ("warn" if has_warn else "normal")

        # 生成摘要
        total_stations = analysis.get("total_stations", 0)
        summary = anomaly_report.get("summary", "分析完成")
        if bottlenecks:
            top_bn = bottlenecks[0]
            summary += f" | 瓶颈: {top_bn.node_name}(严重度 {top_bn.severity:.2f})"

        decision = {
            "severity": overall_severity,
            "alerts": alerts,
            "summary": summary,
            "bottlenecks": [
                {
                    "node_id": b.node_id,
                    "node_name": b.node_name,
                    "severity": b.severity,
                    "cause": b.cause,
                }
                for b in bottlenecks
            ],
            "total_stations": total_stations,
            "alert_count": len(alerts),
            # Phase 5: AI 来源信息透传至前端
            "ai_provider": anomaly_report.get("ai_provider", "MockAdapter"),
            "ai_analyzed": anomaly_report.get("ai_analyzed", False),
            "ai_model": anomaly_report.get("ai_model", "rule-engine"),
            "optimizations": analysis.get("optimizations", []),
        }

        logger.info(
            "[MonitorAgent] Decision: severity=%s, alerts=%d, bottlenecks=%d",
            overall_severity, len(alerts), len(bottlenecks),
        )

        return decision

    # ============================================================
    #  Phase 4: act —— 发布事件
    # ============================================================

    async def act(self, decision: dict) -> dict:
        """通过 EventBus 发布 AnomalyDetected + BottleneckDetected 事件。

        每个告警发布一个独立的 AnomalyDetected 事件，
        每个瓶颈发布一个独立的 BottleneckDetected 事件，
        Dashboard 通过 WebSocket 实时接收。

        Phase 5: 所有事件携带 ai_provider/ai_analyzed/ai_model 字段，
        瓶颈事件额外附带优化建议。

        Returns:
            {"published_events": int, "event_ids": [str, ...]}
        """
        alerts = decision.get("alerts", [])
        bottlenecks = decision.get("bottlenecks", [])
        optimizations = decision.get("optimizations", [])
        ai_provider = decision.get("ai_provider", "MockAdapter")
        ai_analyzed = decision.get("ai_analyzed", False)
        ai_model = decision.get("ai_model", "rule-engine")
        event_ids: list[str] = []

        if self._event_bus is None:
            logger.warning("EventBus not set, skipping event publish")
            return {"published_events": 0, "event_ids": []}

        from domain.events.domain_events import AnomalyDetected, BottleneckDetected

        # —— 发布告警事件（携带 AI 来源标记） ——
        for alert in alerts:
            event = AnomalyDetected(
                source=self.agent_id,
                severity=alert["severity"],
                payload={
                    "stationId": alert["stationId"],
                    "metric": alert["metric"],
                    "value": alert["value"],
                    "threshold": alert["threshold"],
                    "summary": alert["message"],
                    "aiProvider": ai_provider,
                    "aiAnalyzed": ai_analyzed,
                    "aiModel": ai_model,
                },
            )
            await self._event_bus.publish(event)
            event_ids.append(event.event_id)

        # —— 发布瓶颈事件（附带优化建议） ——
        for bn in bottlenecks:
            event = BottleneckDetected(
                source=self.agent_id,
                severity="info",
                payload={
                    "stationId": bn["node_id"],
                    "stationName": bn["node_name"],
                    "severity": bn["severity"],      # 瓶颈严重度 0.0~1.0
                    "cause": bn["cause"],
                    "summary": f"瓶颈工位: {bn['node_name']} — {bn['cause']}",
                    "aiProvider": ai_provider,
                    "aiAnalyzed": ai_analyzed,
                    "aiModel": ai_model,
                    "optimizations": optimizations,
                },
            )
            await self._event_bus.publish(event)
            event_ids.append(event.event_id)

        logger.info(
            "[MonitorAgent] Published %d event(s): alerts=%d, bottlenecks=%d, ai=%s",
            len(event_ids), len(alerts), len(bottlenecks), ai_provider,
        )

        return {"published_events": len(event_ids), "event_ids": event_ids}

    # ============================================================
    #  钩子: reflect —— 记录执行效果
    # ============================================================

    async def reflect(self, decision: dict, result: dict) -> None:
        """反思执行效果，记录日志。"""
        published = result.get("published_events", 0)
        logger.info(
            "[%s] Execution complete: severity=%s, alerts=%d, events_published=%d",
            self.agent_id,
            decision.get("severity", "unknown"),
            decision.get("alert_count", 0),
            published,
        )

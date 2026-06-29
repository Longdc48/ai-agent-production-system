"""OptimAgent —— 流程优化 Agent（Phase 6 核心）。

继承 BaseAgent，实现 Template Method 的 4 个抽象槽位:
- perceive: 读取瓶颈数据 + 当前工位指标
- analyze: 调用 AIAdapter.recommend_optimization() 生成多方案
- decide: 方案排序 + 代价/效果评估 + 对比摘要
- act: 通过 EventBus 发布 OptimizationProposed 事件

与 MonitorAgent 的关系:
  MonitorAgent → 检测瓶颈 + 发布 BottleneckDetected
  OptimAgent   → 订阅瓶颈事件 → 生成优化方案 → 发布 OptimizationProposed
"""

import logging
from datetime import datetime, timezone

from agents.base_agent import BaseAgent
from agents.agent_context import AgentContext

logger = logging.getLogger(__name__)


class OptimAgent(BaseAgent):
    """流程优化 Agent。

    触发方式: 订阅 BottleneckDetected 事件（事件驱动）。

    输出: OptimizationProposed 事件 → Dashboard 优化方案卡片
    """

    def __init__(
        self,
        agent_id: str,
        ai_adapter,
        event_bus=None,
        timeout: float = 30.0,
    ):
        super().__init__(agent_id=agent_id, timeout=timeout)
        self._ai_adapter = ai_adapter
        self._event_bus = event_bus

    # ============================================================
    #  Phase 1: perceive — 读取瓶颈 + 上下文
    # ============================================================

    async def perceive(self, context: AgentContext) -> dict:
        """获取当前瓶颈和产线上下文。

        Returns:
            {"bottleneck": dict, "stations": list, "trigger": str}
        """
        bottleneck = context.metadata.get("bottleneck", {})
        stations = context.metadata.get("stations", [])

        logger.info(
            "[%s] Perceived: bottleneck=%s, stations=%d",
            context.execution_id,
            bottleneck.get("node_name", "unknown"),
            len(stations),
        )

        return {
            "bottleneck": bottleneck,
            "stations": stations,
            "trigger": context.trigger.value,
        }

    # ============================================================
    #  Phase 2: analyze — 生成多方案
    # ============================================================

    async def analyze(self, data: dict) -> dict:
        """调用 AI 生成 2-3 套优化方案（多方案对比）。

        策略:
        - Scheme A (quick): 低投入快赢方案
        - Scheme B (major): 重大改进方案
        - Scheme C (balance): 综合平衡方案

        Returns:
            {"schemes": [Scheme, ...], "bottleneck": dict}
        """
        bottleneck = data.get("bottleneck", {})
        stations = data.get("stations", [])

        # 构造不同角度的优化提示
        scheme_hints = [
            {
                "key": "quick",
                "label": "方案 A: 快赢优化",
                "description": "低成本、立即见效的调整措施",
                "hint": "请从低成本、快速见效的角度给出优化建议。侧重于参数调整、排程微调、缓冲区优化。",
            },
            {
                "key": "major",
                "label": "方案 B: 深度优化",
                "description": "需要一定投入但效果显著的改进方案",
                "hint": "请从设备维护、工艺改进、自动化升级的角度给出优化建议。",
            },
            {
                "key": "balance",
                "label": "方案 C: 综合平衡",
                "description": "兼顾成本与效果的折中方案",
                "hint": (
                    "请给出一个综合平衡的建议组合，"
                    "既包含一些低成本调整，也包含一项关键改进措施。"
                ),
            },
        ]

        schemes = []
        for hint in scheme_hints:
            try:
                opt = await self._ai_adapter.recommend_optimization(
                    bottleneck, {
                        "station_count": len(stations),
                        "scenario": hint["hint"],
                        "all_metrics": [
                            {"id": s.get("id", s.get("node_id", "")),
                             "oee": s.get("oee", 0),
                             "throughput": s.get("throughput", 0)}
                            for s in stations
                        ],
                    },
                )
                recs = opt.get("recommendations", [])
                if recs:
                    schemes.append({
                        "key": hint["key"],
                        "label": hint["label"],
                        "description": hint["description"],
                        "recommendations": recs,
                        "source": opt.get("source", "AI 分析"),
                    })
            except Exception as exc:
                logger.warning("Scheme %s generation failed: %s", hint["key"], exc)

        # 无方案时降级：生成 1 套通用方案
        if not schemes:
            try:
                opt = await self._ai_adapter.recommend_optimization(bottleneck, {
                    "station_count": len(stations),
                    "all_metrics": [],
                })
                recs = opt.get("recommendations", [])
                if recs:
                    schemes.append({
                        "key": "default",
                        "label": "优化建议",
                        "description": "通用优化方案",
                        "recommendations": recs,
                        "source": opt.get("source", "AI 分析"),
                    })
            except Exception as exc:
                logger.warning("Fallback optimization failed: %s", exc)

        logger.info(
            "[OptimAgent] Generated %d optimization scheme(s)",
            len(schemes),
        )

        return {
            "schemes": schemes,
            "bottleneck": bottleneck,
            "total_stations": len(stations),
        }

    # ============================================================
    #  Phase 3: decide — 方案排序 + 评估
    # ============================================================

    async def decide(self, analysis: dict) -> dict:
        """评估并排序优化方案。

        决策逻辑:
        - 方案数 >= 2 → 多方案对比模式
        - 方案数 = 1 → 直接推荐
        - 方案数 = 0 → 无法生成建议
        """
        schemes = analysis.get("schemes", [])
        bottleneck = analysis.get("bottleneck", {})

        # 为每个方案附加评估
        evaluated = []
        for i, scheme in enumerate(schemes):
            cost_estimate = self._estimate_cost(scheme)
            impact_estimate = self._estimate_impact(bottleneck, scheme)
            score = impact_estimate / max(cost_estimate, 1)

            evaluated.append({
                **scheme,
                "estimated_cost": cost_estimate,
                "estimated_impact": impact_estimate,
                "score": round(score, 2),
            })

        # 按综合评分降序
        evaluated.sort(key=lambda s: s["score"], reverse=True)

        summary = (
            f"生成 {len(evaluated)} 套优化方案，推荐「{evaluated[0]['label']}」"
            if evaluated
            else "无法生成优化方案"
        )

        logger.info("[OptimAgent] Decision: %s", summary)

        return {
            "severity": "info",
            "schemes": evaluated,
            "summary": summary,
            "bottleneck": bottleneck,
            "total_stations": analysis.get("total_stations", 0),
            "totalSchemes": len(evaluated),
        }

    def _estimate_cost(self, scheme: dict) -> int:
        """估算方案成本（1-10 分制）。"""
        key = scheme.get("key", "")
        costs = {"quick": 1, "balance": 4, "major": 7, "default": 3}
        return costs.get(key, 5)

    def _estimate_impact(self, bottleneck: dict, scheme: dict) -> int:
        """估算方案效果（1-10 分制）。"""
        key = scheme.get("key", "")
        impacts = {"quick": 3, "balance": 6, "major": 9, "default": 5}
        return impacts.get(key, 5)

    # ============================================================
    #  Phase 4: act — 发布优化方案事件
    # ============================================================

    async def act(self, decision: dict) -> dict:
        """发布 OptimizationProposed 事件。"""
        schemes = decision.get("schemes", [])
        bottleneck = decision.get("bottleneck", {})

        if self._event_bus is None or not schemes:
            return {"published_events": 0}

        from domain.events.domain_events import OptimizationProposed

        event = OptimizationProposed(
            source=self.agent_id,
            severity="info",
            payload={
                "stationId": bottleneck.get("node_id", ""),
                "stationName": bottleneck.get("node_name", ""),
                "schemes": schemes,
                "summary": decision.get("summary", ""),
                "totalSchemes": len(schemes),
            },
        )
        await self._event_bus.publish(event)

        logger.info(
            "[OptimAgent] Published OptimizationProposed: %d schemes",
            len(schemes),
        )

        return {"published_events": 1}

    # ============================================================
    #  钩子
    # ============================================================

    async def reflect(self, decision: dict, result: dict) -> None:
        schemes_count = len(decision.get("schemes", []))
        logger.info(
            "[%s] Optimization complete: %d schemes generated",
            self.agent_id, schemes_count,
        )

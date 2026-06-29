"""MockAdapter —— MVP 默认 AI 适配器（不调用真实 LLM）。

实现 AIAdapter 接口，返回基于规则和阈值的预设分析结果。
用于演示阶段，无需 API Key 即可跑通完整链路。

Phase 2 实现 detect_anomaly，其余方法返回合理的空结果。
"""

import logging

from infrastructure.ai.base_adapter import AIAdapter

logger = logging.getLogger(__name__)


# ============================================================
#  优化建议规则库（Phase 5）
# ============================================================

SUGGESTIONS_LIBRARY = {
    "OEE": [
        "检查设备运行参数，确认是否存在非计划停机或微停",
        "分析设备综合效率损失来源（可用性/性能/质量），优先解决占比最大的损失",
        "建议安排预防性维护，减少非计划停机时间",
    ],
    "利用率": [
        "检查上下游物料供应是否及时，减少待料等待时间",
        "优化换线流程，缩短切换时间（SMED 快速换模）",
        "评估是否需要增加前道工序的在制品缓冲区",
    ],
    "不良率": [
        "检查关键工艺参数（温度/压力/速度）是否偏离标准范围",
        "加强来料检验，排除原材料质量问题",
        "建议在该工位后增加 AOI/SPI 质量检测频次",
    ],
    "设备状态": [
        "立即安排维修人员排查设备故障",
        "检查备件库存，确认关键易损件有足够备货",
        "评估是否需要启动备用设备或调整排产计划",
    ],
    "吞吐量": [
        "分析该工位是否为产线瓶颈，计算 TOC 约束理论下的最优投料节奏",
        "检查设备运行速度是否达到额定值，是否存在降速运行",
        "评估是否可以通过并行作业或外协加工分担产能压力",
    ],
}

SUGGESTIONS_FALLBACK = [
    "建议人工排查该工位运行状态，确认设备参数是否偏离标准值",
    "检查上下游工序的物料流转是否顺畅",
    "查看该工位最近一次维护记录，评估是否需要预防性维护",
]


class MockAdapter(AIAdapter):
    """Mock AI 适配器 —— 基于规则的异常检测。

    不调用任何外部 API，使用阈值配置做简单的规则判断:
    - OEE 低于 oee_warn / oee_critical → 告警
    - defect_rate 高于 defect_rate_warn / defect_rate_critical → 告警
    - WIP 超过 buffer_capacity * wip_ratio_warn → 告警

    设计意图: 证明 AIAdapter 接口可以工作，真实 LLM 适配器只需
    替换实现即可（都实现同一接口）。
    """

    def __init__(self, thresholds: dict | None = None):
        super().__init__(name="MockAdapter", model="mock-v1")
        self._thresholds = thresholds or {}
        logger.info("MockAdapter initialized with thresholds: %s", self._thresholds)

    # ============================================================
    #  detect_anomaly —— MonitorAgent 核心调用
    # ============================================================

    async def detect_anomaly(
        self,
        station_metrics: list,   # list[MetricsSnapshot]
        baseline,                 # MetricsBaseline
    ) -> dict:
        """基于阈值的异常检测。

        对每个工位逐项检查:
        - OEE < critical → severity=critical
        - OEE < warn → severity=warn
        - defect_rate > critical → severity=critical
        - defect_rate > warn → severity=warn
        - WIP ratio > warn → severity=info

        Returns:
            dict: {
                "overall_status": "normal" | "warn" | "critical",
                "anomalies": [AnomalyItem, ...],
                "summary": str,
                "station_count": int,
            }
        """
        oee_warn = self._thresholds.get("oee_warn", 0.85)
        oee_critical = self._thresholds.get("oee_critical", 0.70)
        dr_warn = self._thresholds.get("defect_rate_warn", 0.02)
        dr_critical = self._thresholds.get("defect_rate_critical", 0.05)
        wip_ratio_warn = self._thresholds.get("wip_ratio_warn", 0.8)

        anomalies: list[dict] = []
        overall_severity = "normal"

        for snapshot in station_metrics:
            station_anomalies = self._check_oee(snapshot, oee_warn, oee_critical)
            station_anomalies += self._check_defect_rate(snapshot, dr_warn, dr_critical)
            station_anomalies += self._check_wip(snapshot, wip_ratio_warn)
            station_anomalies += self._check_machine_status(snapshot)

            for anomaly in station_anomalies:
                anomalies.append(anomaly)
                # 提升整体状态到最高严重级别
                if anomaly["severity"] == "critical":
                    overall_severity = "critical"
                elif anomaly["severity"] == "warn" and overall_severity != "critical":
                    overall_severity = "warn"

        # 生成摘要
        critical_count = sum(1 for a in anomalies if a["severity"] == "critical")
        warn_count = sum(1 for a in anomalies if a["severity"] == "warn")
        info_count = sum(1 for a in anomalies if a["severity"] == "info")

        summary_parts = []
        if critical_count:
            summary_parts.append(f"{critical_count} critical")
        if warn_count:
            summary_parts.append(f"{warn_count} warning")
        if info_count:
            summary_parts.append(f"{info_count} info")

        summary = (
            f"检测到 {', '.join(summary_parts)} 告警"
            if summary_parts
            else "所有工位运行正常"
        )

        logger.info("MockAdapter: %s (%d anomalies)", summary, len(anomalies))

        return {
            "overall_status": overall_severity,
            "anomalies": anomalies,
            "summary": summary,
            "station_count": len(station_metrics),
        }

    def _check_oee(self, snapshot, oee_warn: float, oee_critical: float) -> list[dict]:
        """检查 OEE 指标。"""
        results = []
        # 注意：OEE 值不可能 < 0，但 frozen dataclass 保证这一点
        if snapshot.oee < oee_critical and snapshot.oee >= 0:
            results.append({
                "station_id": snapshot.node_id,
                "metric": "OEE",
                "value": snapshot.oee,
                "threshold": oee_critical,
                "severity": "critical",
                "message": (
                    f"OEE={snapshot.oee:.1%} 低于临界阈值 {oee_critical:.0%}"
                ),
            })
        elif snapshot.oee < oee_warn:
            results.append({
                "station_id": snapshot.node_id,
                "metric": "OEE",
                "value": snapshot.oee,
                "threshold": oee_warn,
                "severity": "warn",
                "message": (
                    f"OEE={snapshot.oee:.1%} 低于预警阈值 {oee_warn:.0%}"
                ),
            })
        return results

    def _check_defect_rate(self, snapshot, dr_warn: float, dr_critical: float) -> list[dict]:
        """检查不良率。"""
        results = []
        if snapshot.defect_rate > dr_critical:
            results.append({
                "station_id": snapshot.node_id,
                "metric": "defect_rate",
                "value": snapshot.defect_rate,
                "threshold": dr_critical,
                "severity": "critical",
                "message": (
                    f"不良率={snapshot.defect_rate:.2%} 超过临界阈值 {dr_critical:.2%}"
                ),
            })
        elif snapshot.defect_rate > dr_warn:
            results.append({
                "station_id": snapshot.node_id,
                "metric": "defect_rate",
                "value": snapshot.defect_rate,
                "threshold": dr_warn,
                "severity": "warn",
                "message": (
                    f"不良率={snapshot.defect_rate:.2%} 超过预警阈值 {dr_warn:.2%}"
                ),
            })
        return results

    def _check_wip(self, snapshot, wip_ratio_warn: float) -> list[dict]:
        """检查在制品堆积（简化：通过 WIP 值判断）。"""
        results = []
        # WIP 阈值在配置中为比例，但 snapshot 中 WIP 是绝对值
        # 这里使用一个合理的绝对阈值（buffer_capacity * wip_ratio）
        # snapshot 没有直接携带 buffer_capacity，因此使用实际 WIP 值
        # 简化处理: WIP > 8 时告警（对应 buffer_capacity * 0.8 ≈ 8）
        if snapshot.wip > 8:
            results.append({
                "station_id": snapshot.node_id,
                "metric": "WIP",
                "value": snapshot.wip,
                "threshold": 8,
                "severity": "info",
                "message": f"在制品={snapshot.wip} 件，缓冲区接近满载",
            })
        return results

    def _check_machine_status(self, snapshot) -> list[dict]:
        """检查设备状态。"""
        results = []
        if snapshot.machine_status == "maintenance":
            results.append({
                "station_id": snapshot.node_id,
                "metric": "machine_status",
                "value": snapshot.machine_status,
                "threshold": "running",
                "severity": "critical",
                "message": "设备停机维护中！",
            })
        elif snapshot.machine_status == "idle":
            results.append({
                "station_id": snapshot.node_id,
                "metric": "machine_status",
                "value": snapshot.machine_status,
                "threshold": "running",
                "severity": "warn",
                "message": "设备空闲，可能断料或上游阻塞",
            })
        return results

    # ============================================================
    #  Post-MVP 方法 —— 返回空结果
    # ============================================================

    async def recommend_optimization(self, bottleneck, context: dict) -> dict:
        """基于瓶颈根因生成预设优化建议（规则匹配）。

        Phase 5: 不再返回空结果，根据 cause 关键词匹配建议库。
        """
        suggestions = SUGGESTIONS_LIBRARY

        recs: list[str] = []
        # 兼容 Bottleneck 对象或 dict
        if isinstance(bottleneck, dict):
            cause = bottleneck.get("cause", "")
        else:
            cause = getattr(bottleneck, "cause", "") if hasattr(bottleneck, "cause") else ""

        for keyword, advice_list in suggestions.items():
            if keyword in cause:
                recs.extend(advice_list)

        if not recs:
            recs = list(SUGGESTIONS_FALLBACK)

        return {
            "recommendations": recs[:3],  # 最多 3 条
            "source": "规则匹配（MockAdapter）",
        }

    async def optimize_schedule(self, orders: list, lines: list, constraints: dict) -> dict:
        return {
            "schedule": [],
            "summary": "MockAdapter: 排程优化功能在 Post-MVP 阶段实现",
        }

    async def analyze_metrics(self, metrics: list, context: dict) -> dict:
        return {
            "analysis": {},
            "summary": "MockAdapter: 通用指标分析在 Post-MVP 阶段实现",
        }

    async def chat(self, messages: list[dict], output_schema: dict | None = None) -> dict:
        return {
            "response": "MockAdapter: LLM 对话功能在 Post-MVP 阶段实现",
        }

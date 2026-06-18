"""TongyiAdapter —— 通义千问 AI 适配器（真实 LLM 调用）。

实现 AIAdapter 接口，通过阿里云 DashScope API 调用通义千问大模型。
API 兼容 OpenAI 格式，使用 /compatible-mode/v1 端点。

环境要求:
- DASHSCOPE_API_KEY 环境变量，或在 YAML ai.api_key 中配置
- 模型: qwen-turbo（默认）/ qwen-plus / qwen-max
- 网络可访问 https://dashscope.aliyuncs.com

优雅降级:
- 无 API Key → 降级为内建规则引擎（保留 MockAdapter 能力）
- API 调用失败 → 降级为规则引擎
- 响应解析失败 → 降级为规则引擎
"""

import json
import logging
import os
import re
from datetime import datetime, timezone

import httpx

from infrastructure.ai.base_adapter import AIAdapter

logger = logging.getLogger(__name__)

# DashScope OpenAI 兼容端点
DASHSCOPE_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"

# 默认模型
DEFAULT_MODEL = "qwen-turbo"


class TongyiAdapter(AIAdapter):
    """通义千问 AI 适配器。

    使用示例:
        adapter = TongyiAdapter(api_key="sk-xxx", model="qwen-plus")
        report = await adapter.detect_anomaly(stations, baseline)
    """

    def __init__(
        self,
        api_key: str | None = None,
        model: str = DEFAULT_MODEL,
        thresholds: dict | None = None,
        timeout: float = 30.0,
    ):
        super().__init__(name="TongyiAdapter", model=model)
        self._api_key = api_key or os.environ.get("DASHSCOPE_API_KEY", "")
        self._thresholds = thresholds or {}
        self._timeout = timeout
        self._client: httpx.AsyncClient | None = None

        if self._api_key:
            logger.info("TongyiAdapter: model=%s, api_key=%s...", model, self._api_key[:8])
        else:
            logger.warning(
                "TongyiAdapter: No API key set — will use rule-based fallback. "
                "Set DASHSCOPE_API_KEY env var or ai.api_key in YAML config."
            )

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url=DASHSCOPE_BASE_URL,
                headers={
                    "Authorization": f"Bearer {self._api_key}",
                    "Content-Type": "application/json",
                },
                timeout=self._timeout,
            )
        return self._client

    async def close(self) -> None:
        if self._client:
            await self._client.aclose()
            self._client = None

    # ============================================================
    #  detect_anomaly —— 核心方法
    # ============================================================

    async def detect_anomaly(
        self,
        station_metrics: list,
        baseline,
    ) -> dict:
        """调用通义千问进行异常检测。

        流程:
        1. 构造 Prompt（包含工位指标 + 历史基线）
        2. 调用 DashScope API
        3. 解析 JSON 响应
        4. 失败时降级为规则引擎

        Returns:
            {"overall_status": str, "anomalies": [...], "summary": str, ...}
        """
        # 无 API Key 时降级
        if not self._api_key:
            logger.warning("TongyiAdapter: No API key, falling back to rule engine")
            return await self._rule_based_detect(station_metrics)

        try:
            result = await self._call_llm(station_metrics, baseline)
            return result
        except Exception as exc:
            logger.warning("TongyiAdapter: LLM call failed (%s), falling back to rule engine", exc)
            return await self._rule_based_detect(station_metrics)

    async def _call_llm(self, station_metrics: list, baseline) -> dict:
        """调用通义千问 LLM 进行异常检测。"""
        prompt = self._build_prompt(station_metrics, baseline)

        client = await self._get_client()
        response = await client.post(
            "/chat/completions",
            json={
                "model": self.model,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.1,  # 低温度保证稳定输出
                "max_tokens": 1024,
            },
        )
        response.raise_for_status()
        data = response.json()

        # 提取 LLM 回复
        content = data["choices"][0]["message"]["content"]
        logger.debug("TongyiAdapter response: %s", content[:200])

        # 解析 JSON
        parsed = self._parse_llm_response(content, len(station_metrics))
        return parsed

    def _build_prompt(self, station_metrics: list, baseline) -> str:
        """构造给 LLM 的分析 Prompt。"""
        lines = ["请分析以下 SMT 产线工位的实时指标，检测是否存在异常：", ""]

        # 基线数据
        if baseline:
            lines.append("## 历史基线（过去 24 小时）")
            lines.append(f"- OEE 均值: {baseline.oee_mean:.1%}")
            lines.append(f"- OEE 标准差: {baseline.oee_std:.3f}")
            lines.append(f"- 吞吐量均值: {baseline.throughput_mean:.1f} 件/h")
            lines.append(f"- 不良率 P95: {baseline.defect_rate_p95:.2%}")
            lines.append("")

        # 当前指标
        lines.append("## 当前工位实时指标")
        for s in station_metrics:
            lines.append(f"### {s.node_id}")
            lines.append(f"- OEE: {s.oee:.1%}")
            lines.append(f"- 吞吐量: {s.throughput:.1f} 件/h")
            lines.append(f"- 利用率: {s.utilization:.1%}")
            lines.append(f"- 不良率: {s.defect_rate:.2%}")
            lines.append(f"- 在制品: {s.wip} 件")
            lines.append(f"- 设备状态: {s.machine_status}")
            lines.append("")

        # 阈值参考
        lines.append("## 告警阈值")
        lines.append(f"- OEE 预警: <{self._thresholds.get('oee_warn', 0.85):.0%}")
        lines.append(f"- OEE 临界: <{self._thresholds.get('oee_critical', 0.70):.0%}")
        lines.append(f"- 不良率预警: >{self._thresholds.get('defect_rate_warn', 0.02):.0%}")
        lines.append(f"- 不良率临界: >{self._thresholds.get('defect_rate_critical', 0.05):.0%}")

        return "\n".join(lines)

    def _parse_llm_response(self, content: str, station_count: int) -> dict:
        """解析 LLM 返回的 JSON。

        支持两种格式:
        1. 纯 JSON（推荐）
        2. Markdown 代码块中的 JSON
        """
        # 尝试直接解析
        try:
            data = json.loads(content)
            return self._validate_and_normalize(data, station_count)
        except json.JSONDecodeError:
            pass

        # 尝试从 ```json ... ``` 代码块提取
        match = re.search(r'```(?:json)?\s*\n?(.*?)\n?```', content, re.DOTALL)
        if match:
            try:
                data = json.loads(match.group(1))
                return self._validate_and_normalize(data, station_count)
            except json.JSONDecodeError:
                pass

        # 解析失败，降级为规则引擎
        raise ValueError(f"Failed to parse LLM response as JSON: {content[:200]}...")

    def _validate_and_normalize(self, data: dict, station_count: int) -> dict:
        """校验并规范化 LLM 返回的结果格式。"""
        anomalies = data.get("anomalies", [])
        for a in anomalies:
            # 确保必要字段存在
            a.setdefault("station_id", a.get("stationId", "unknown"))
            a.setdefault("severity", "info")
            a.setdefault("message", a.get("summary", ""))

        overall = data.get("overall_status", "normal")
        summary = data.get("summary", f"AI analysis complete: {len(anomalies)} anomalies found")

        return {
            "overall_status": overall,
            "anomalies": anomalies,
            "summary": summary,
            "station_count": station_count,
            "ai_model": self.model,
            "ai_analyzed": True,
        }

    # ============================================================
    #  规则降级引擎（无 API Key 时使用）
    # ============================================================

    async def _rule_based_detect(self, station_metrics: list) -> dict:
        """内建规则引擎 —— 与 MockAdapter 逻辑相同，作为降级方案。"""
        from infrastructure.ai.mock_adapter import MockAdapter
        from domain.metrics.baseline import MetricsBaseline

        fallback = MockAdapter(thresholds=self._thresholds)
        baseline = MetricsBaseline(
            oee_mean=0.88, oee_std=0.05,
            throughput_mean=100.0, defect_rate_p95=0.03,
        )
        result = await fallback.detect_anomaly(station_metrics, baseline)
        result["ai_model"] = "rule-engine (fallback)"
        result["ai_analyzed"] = False
        return result

    # ============================================================
    #  Post-MVP 方法
    # ============================================================

    async def recommend_optimization(self, bottleneck, context: dict) -> dict:
        return {
            "recommendations": [],
            "summary": "TongyiAdapter: 优化建议在 Post-MVP 实现",
        }

    async def optimize_schedule(self, orders: list, lines: list, constraints: dict) -> dict:
        return {
            "schedule": [],
            "summary": "TongyiAdapter: 排程优化在 Post-MVP 实现",
        }

    async def analyze_metrics(self, metrics: list, context: dict) -> dict:
        return {
            "analysis": {},
            "summary": "TongyiAdapter: 通用分析在 Post-MVP 实现",
        }

    async def chat(self, messages: list[dict], output_schema: dict | None = None) -> dict:
        if not self._api_key:
            return {"response": "TongyiAdapter: 无 API Key，无法调用 LLM"}
        try:
            client = await self._get_client()
            response = await client.post(
                "/chat/completions",
                json={
                    "model": self.model,
                    "messages": messages,
                    "temperature": 0.7,
                },
            )
            response.raise_for_status()
            data = response.json()
            return {"response": data["choices"][0]["message"]["content"]}
        except Exception as exc:
            return {"response": f"LLM call failed: {exc}"}


# ============================================================
#  System Prompt
# ============================================================

SYSTEM_PROMPT = """你是一个工业生产线监控专家 AI。你的任务是分析 SMT 产线工位的实时指标并检测异常。

请严格按照以下 JSON 格式返回分析结果（只返回 JSON，不要其他文字）：
{
  "overall_status": "normal" | "warn" | "critical",
  "summary": "一句话总结产线整体状态",
  "anomalies": [
    {
      "station_id": "工位 ID",
      "metric": "指标名（OEE/defect_rate/WIP/machine_status）",
      "value": 当前值,
      "threshold": 阈值,
      "severity": "info" | "warn" | "critical",
      "message": "人类可读的中文告警描述"
    }
  ]
}

分析规则：
1. OEE < 70% → critical, OEE < 85% → warn
2. 不良率 > 5% → critical, > 2% → warn
3. WIP > 8 件 → info（缓冲区接近满载）
4. machine_status = "maintenance" → critical, "idle" → warn
5. 如果所有工位正常，anomalies 返回空数组 []

请基于数据和阈值做出判断，不要编造不存在的异常。"""

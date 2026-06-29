"""OpenAICompatibleAdapter —— 通用 LLM 适配器基类（Template Method 模式）。

Phase 4 架构升级：将 LLM 调用流程（HTTP → Prompt → 解析 → 降级）
抽取为抽象基类，子类只需定义 endpoint + model + system_prompt 三个配置项。

支持所有 OpenAI 兼容 API：
- 通义千问 (DashScope)
- DeepSeek
- 以及任何兼容 /chat/completions 端点的模型

降级策略（三层）：
1. 无 API Key → 规则引擎
2. API 调用失败 → 规则引擎
3. 响应解析失败 → 规则引擎
"""

import json
import logging
import os
import re
from abc import abstractmethod

import httpx

from infrastructure.ai.base_adapter import AIAdapter

logger = logging.getLogger(__name__)


class OpenAICompatibleAdapter(AIAdapter):
    """OpenAI 兼容 API 适配器基类。

    子类必须覆写:
    - _endpoint: str          API 端点 URL
    - _default_model: str      默认模型名
    - _env_key_name: str       环境变量名（如 "DASHSCOPE_API_KEY"）
    - _system_prompt: str      System Prompt 文本

    子类可选覆写:
    - _adapter_display_name: str  显示名称（默认取类名）
    """

    # —— 子类必须覆写的配置 ——
    _endpoint: str = ""
    _default_model: str = ""
    _env_key_name: str = ""
    _system_prompt: str = ""
    _adapter_display_name: str = ""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        thresholds: dict | None = None,
        timeout: float = 30.0,
    ):
        display_name = self._adapter_display_name or self.__class__.__name__
        model_name = model or self._default_model
        super().__init__(name=display_name, model=model_name)

        self._api_key = api_key or os.environ.get(self._env_key_name, "")
        self._thresholds = thresholds or {}
        self._timeout = timeout
        self._client: httpx.AsyncClient | None = None

        if self._api_key:
            logger.info(
                "%s: endpoint=%s, model=%s, api_key=%s...",
                display_name, self._endpoint, model_name, self._api_key[:8],
            )
        else:
            logger.warning(
                "%s: No API key set — will use rule-based fallback. "
                "Set %s env var or ai.api_key in YAML config.",
                display_name, self._env_key_name,
            )

    async def _get_client(self) -> httpx.AsyncClient:
        """懒初始化 HTTP 客户端。"""
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url=self._endpoint,
                headers={
                    "Authorization": f"Bearer {self._api_key}",
                    "Content-Type": "application/json",
                },
                timeout=self._timeout,
            )
        return self._client

    async def close(self) -> None:
        """关闭 HTTP 客户端。"""
        if self._client:
            await self._client.aclose()
            self._client = None

    # ============================================================
    #  detect_anomaly —— Template Method ★
    # ============================================================

    async def detect_anomaly(
        self,
        station_metrics: list,
        baseline,
        trend_data: dict[str, list] | None = None,
    ) -> dict:
        """异常检测（Template Method 核心）。

        流程（子类无需关心）:
        1. 无 API Key → 降级为规则引擎
        2. 调用 LLM API
        3. 解析 JSON 响应
        4. 任意步骤失败 → 降级为规则引擎
        """
        if not self._api_key:
            logger.warning("%s: No API key, falling back to rule engine", self.name)
            return await self._rule_based_detect(station_metrics)

        try:
            result = await self._call_llm(station_metrics, baseline, trend_data)
            return result
        except Exception as exc:
            logger.warning(
                "%s: LLM call failed (%s), falling back to rule engine", self.name, exc,
            )
            return await self._rule_based_detect(station_metrics)

    async def _call_llm(self, station_metrics: list, baseline, trend_data=None) -> dict:
        """调用 OpenAI 兼容 API 进行异常检测。"""
        prompt = self._build_prompt(station_metrics, baseline, trend_data)

        client = await self._get_client()
        response = await client.post(
            "/chat/completions",
            json={
                "model": self.model,
                "messages": [
                    {"role": "system", "content": self._system_prompt},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.1,
                "max_tokens": 1024,
            },
        )
        response.raise_for_status()
        data = response.json()

        content = data["choices"][0]["message"]["content"]
        logger.debug("%s response: %s", self.name, content[:200])

        parsed = self._parse_llm_response(content, len(station_metrics))
        return parsed

    def _build_prompt(self, station_metrics: list, baseline, trend_data=None) -> str:
        """构造分析 Prompt（含趋势数据）。"""
        lines = ["请分析以下 SMT 产线工位的实时指标和近期趋势，检测是否存在异常：", ""]

        if baseline:
            lines.append("## 历史基线（过去 24 小时）")
            lines.append(f"- OEE 均值: {baseline.oee_mean:.1%}")
            lines.append(f"- OEE 标准差: {baseline.oee_std:.3f}")
            lines.append(f"- 吞吐量均值: {baseline.throughput_mean:.1f} 件/h")
            lines.append(f"- 不良率 P95: {baseline.defect_rate_p95:.2%}")
            lines.append("")

        lines.append("## 当前工位实时指标")
        for s in station_metrics:
            lines.append(f"### {s.node_id}")
            lines.append(f"- OEE: {s.oee:.1%}")
            lines.append(f"- 吞吐量: {s.throughput:.1f} 件/h")
            lines.append(f"- 利用率: {s.utilization:.1%}")
            lines.append(f"- 不良率: {s.defect_rate:.2%}")
            lines.append(f"- 在制品: {s.wip} 件")
            lines.append(f"- 设备状态: {s.machine_status}")

            # —— 趋势数据 ——
            if trend_data and s.node_id in trend_data:
                history = trend_data[s.node_id]
                if history:
                    lines.append(f"- **最近 {len(history)} 周期趋势**:")
                    oees = [f"{h['oee']:.1%}" for h in history]
                    lines.append(f"  OEE: {' → '.join(oees)}")
                    defects = [f"{h['defect_rate']:.2%}" for h in history]
                    lines.append(f"  不良率: {' → '.join(defects)}")
                    wips = [str(h['wip']) for h in history]
                    lines.append(f"  WIP: {' → '.join(wips)}")

                    # 趋势方向提示
                    if len(history) >= 2:
                        first_oee = history[0]['oee']
                        last_oee = history[-1]['oee']
                        if last_oee < first_oee - 0.03:
                            lines.append(f"  ⚠ 趋势: OEE 持续下降（{first_oee:.1%}→{last_oee:.1%}），疑似渐进性恶化")
                        elif last_oee > first_oee + 0.03:
                            lines.append(f"  ✅ 趋势: OEE 持续回升（{first_oee:.1%}→{last_oee:.1%}），恢复中")
            lines.append("")

        lines.append("## 告警阈值")
        lines.append(f"- OEE 预警: <{self._thresholds.get('oee_warn', 0.85):.0%}")
        lines.append(f"- OEE 临界: <{self._thresholds.get('oee_critical', 0.70):.0%}")
        lines.append(f"- 不良率预警: >{self._thresholds.get('defect_rate_warn', 0.02):.0%}")
        lines.append(f"- 不良率临界: >{self._thresholds.get('defect_rate_critical', 0.05):.0%}")
        lines.append("")
        lines.append("**重要提示**: 不仅要看当前值是否超标，还要结合趋势方向判断根因。")
        lines.append("- 持续下降趋势 → 渐进性恶化，建议预防性维护")
        lines.append("- 突然单点异常 → 突发故障，建议立即排查")
        lines.append("- 多指标联动异常 → 系统性瓶颈，建议全流程分析")

        return "\n".join(lines)

    def _parse_llm_response(self, content: str, station_count: int) -> dict:
        """解析 LLM 返回的 JSON（支持纯 JSON + Markdown 代码块）。"""
        # 直接 JSON
        try:
            data = json.loads(content)
            return self._validate_and_normalize(data, station_count)
        except json.JSONDecodeError:
            pass

        # ```json ... ``` 代码块
        match = re.search(r'```(?:json)?\s*\n?(.*?)\n?```', content, re.DOTALL)
        if match:
            try:
                data = json.loads(match.group(1))
                return self._validate_and_normalize(data, station_count)
            except json.JSONDecodeError:
                pass

        raise ValueError(f"Failed to parse LLM response as JSON: {content[:200]}...")

    def _validate_and_normalize(self, data: dict, station_count: int) -> dict:
        """校验并规范化 LLM 返回的结果。"""
        anomalies = data.get("anomalies", [])
        for a in anomalies:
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
            "ai_provider": self.name,
        }

    # ============================================================
    #  规则降级（所有子类共享）
    # ============================================================

    async def _rule_based_detect(self, station_metrics: list) -> dict:
        """内建规则引擎降级方案。"""
        from infrastructure.ai.mock_adapter import MockAdapter
        from domain.metrics.baseline import MetricsBaseline

        fallback = MockAdapter(thresholds=self._thresholds)
        baseline = MetricsBaseline(
            oee_mean=0.88, oee_std=0.05,
            throughput_mean=100.0, defect_rate_p95=0.03,
        )
        result = await fallback.detect_anomaly(station_metrics, baseline)
        result["ai_model"] = f"rule-engine (fallback from {self.name})"
        result["ai_provider"] = self.name
        result["ai_analyzed"] = False
        return result

    # ============================================================
    #  Post-MVP 方法（共享占位实现）
    # ============================================================

    async def recommend_optimization(self, bottleneck, context: dict) -> dict:
        """生成优化建议（Phase 5）。

        API Key 可用时调用 LLM 生成真实建议，否则降级为规则匹配。
        """
        # 无 API Key 时降级为规则引擎
        if not self._api_key:
            from infrastructure.ai.mock_adapter import MockAdapter
            fallback = MockAdapter(thresholds=self._thresholds)
            return await fallback.recommend_optimization(bottleneck, context)

        try:
            if isinstance(bottleneck, dict):
                cause = bottleneck.get("cause", "")
                node_name = bottleneck.get("node_name", "")
                severity = bottleneck.get("severity", 0)
            else:
                cause = getattr(bottleneck, "cause", "") if hasattr(bottleneck, "cause") else ""
                node_name = getattr(bottleneck, "node_name", "") if hasattr(bottleneck, "node_name") else ""
                severity = getattr(bottleneck, "severity", 0) if hasattr(bottleneck, "severity") else 0

            prompt = (
                f"你是工业工程优化专家。以下工位被识别为产线瓶颈：\n\n"
                f"工位: {node_name}\n"
                f"根因: {cause}\n"
                f"严重度: {severity:.0%}\n\n"
                f"请给出 3 条具体、可操作的优化建议。每条建议不超过 30 字。\n"
                f"返回 JSON 格式: {{\"recommendations\": [\"建议1\", \"建议2\", \"建议3\"]}}"
            )

            client = await self._get_client()
            response = await client.post(
                "/chat/completions",
                json={
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": "你是工业工程优化专家。只返回 JSON，不要其他文字。"},
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.3,
                    "max_tokens": 512,
                },
            )
            response.raise_for_status()
            data = response.json()
            content = data["choices"][0]["message"]["content"]

            # 解析 JSON
            import json, re
            try:
                parsed = json.loads(content)
            except json.JSONDecodeError:
                match = re.search(r'```(?:json)?\s*\n?(.*?)\n?```', content, re.DOTALL)
                if match:
                    parsed = json.loads(match.group(1))
                else:
                    raise

            recs = parsed.get("recommendations", [])[:3]
            return {
                "recommendations": recs,
                "source": f"AI 生成（{self.model}）",
            }

        except Exception as exc:
            logger.warning("%s: Optimization LLM call failed (%s), falling back", self.name, exc)
            from infrastructure.ai.mock_adapter import MockAdapter
            fallback = MockAdapter(thresholds=self._thresholds)
            return await fallback.recommend_optimization(bottleneck, context)

    async def optimize_schedule(self, orders: list, lines: list, constraints: dict) -> dict:
        return {
            "schedule": [],
            "summary": f"{self.name}: 排程优化在 Post-MVP 实现",
        }

    async def analyze_metrics(self, metrics: list, context: dict) -> dict:
        return {
            "analysis": {},
            "summary": f"{self.name}: 通用分析在 Post-MVP 实现",
        }

    async def chat(self, messages: list[dict], output_schema: dict | None = None) -> dict:
        """通用 LLM 对话。"""
        if not self._api_key:
            return {"response": f"{self.name}: 无 API Key，无法调用 LLM"}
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
            return {"response": f"{self.name}: LLM call failed: {exc}"}


# ============================================================
#  通用 System Prompt（所有 LLM 适配器共享）
# ============================================================

GENERAL_SYSTEM_PROMPT = """你是一个工业生产线监控专家 AI。你的任务是分析 SMT 产线工位的实时指标并检测异常。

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

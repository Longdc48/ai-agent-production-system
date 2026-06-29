"""TongyiAdapter —— 通义千问 AI 适配器。

Phase 4 重构：继承 OpenAICompatibleAdapter 基类，仅定义配置常量。
LLM 调用 / Prompt 构造 / JSON 解析 / 降级策略 全部由基类提供。
"""

from infrastructure.ai.openai_compatible_adapter import (
    OpenAICompatibleAdapter,
    GENERAL_SYSTEM_PROMPT,
)


class TongyiAdapter(OpenAICompatibleAdapter):
    """通义千问 AI 适配器（阿里云 DashScope）。

    使用示例:
        adapter = TongyiAdapter(api_key="sk-xxx", model="qwen-plus")
        report = await adapter.detect_anomaly(stations, baseline)

    环境变量: DASHSCOPE_API_KEY
    端点: https://dashscope.aliyuncs.com/compatible-mode/v1
    """

    _endpoint = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    _default_model = "qwen-turbo"
    _env_key_name = "DASHSCOPE_API_KEY"
    _system_prompt = GENERAL_SYSTEM_PROMPT
    _adapter_display_name = "TongyiAdapter"

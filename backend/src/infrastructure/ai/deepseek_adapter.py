"""DeepSeekAdapter —— DeepSeek AI 适配器。

继承 OpenAICompatibleAdapter 基类，仅定义配置常量。
DeepSeek API 完全兼容 OpenAI 格式，零额外代码。
"""

from infrastructure.ai.openai_compatible_adapter import (
    OpenAICompatibleAdapter,
    GENERAL_SYSTEM_PROMPT,
)


class DeepSeekAdapter(OpenAICompatibleAdapter):
    """DeepSeek AI 适配器。

    使用示例:
        adapter = DeepSeekAdapter(api_key="sk-xxx", model="deepseek-chat")
        report = await adapter.detect_anomaly(stations, baseline)

    环境变量: DEEPSEEK_API_KEY
    端点: https://api.deepseek.com/v1
    """

    _endpoint = "https://api.deepseek.com/v1"
    _default_model = "deepseek-chat"
    _env_key_name = "DEEPSEEK_API_KEY"
    _system_prompt = GENERAL_SYSTEM_PROMPT
    _adapter_display_name = "DeepSeekAdapter"

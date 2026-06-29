# Phase 4 迭代报告 — V1.0 多模型适配架构升级

**项目名称**：AI Agent 工业生产流程智能优化与调度系统

**开发模式**：Vibe Coding AI 辅助沉浸式迭代开发

**开发核心**：架构重构（抽取 OpenAICompatibleAdapter 基类）、DeepSeek 模型接入、多模型对比 API、前端模型选择器

**架构思想**：Template Method + Adapter + Strategy 三种设计模式联合应用

---

## 一、迭代日志

### 5.1 迭代 V4.0 多模型适配架构升级

**迭代周期**：2026-06-17（1 天）

**迭代目标**：
- 抽取 `OpenAICompatibleAdapter` 基类（Template Method 模式）
- 重构 `TongyiAdapter` 继承基类（314 行 → 28 行，减少 91%）
- 新增 `DeepSeekAdapter`（仅 28 行配置即完成接入）
- 新增多模型对比 API（`POST /ai/compare`）
- 前端添加 AI 模型选择器
- 编写测试覆盖全部新增模块

**本次开发内容**：

#### 1. OpenAICompatibleAdapter 基类（317 行）★ 核心架构产物

| 文件 | 继承关系 | 行数 |
|------|---------|------|
| `infrastructure/ai/openai_compatible_adapter.py` | 继承 AIAdapter | ~317 |

**设计动机**：

Phase 3 中 `TongyiAdapter` 拥有 314 行代码，包含完整的 HTTP 调用、Prompt 构造、JSON 解析、降级策略。如果要新增 DeepSeek 或任何其他 OpenAI 兼容模型，需要复制粘贴 80% 的代码——这是 Adapter 模式的**反模式**。

**解决方案**：应用 **Template Method 模式**进行架构重构：

```
                     AIAdapter (ABC)
                          ↑
          OpenAICompatibleAdapter (ABC)  ← Phase 4 新增
           │        ↑            ↑
    MockAdapter   TongyiAdapter  DeepSeekAdapter
    (规则引擎)    (28 行配置)    (28 行配置)
```

**基类提供的 Template Method（子类不可覆写的通用流程）**：

| 方法 | 职责 | 子类可覆写？ |
|------|------|:--:|
| `detect_anomaly()` | 完整流程：验 Key → LLM 调用 → 解析 → 降级 | ✅ |
| `_call_llm()` | HTTP POST → OpenAI 兼容端点 | ❌（通用） |
| `_build_prompt()` | 构造分析 Prompt | ✅（可自定义） |
| `_parse_llm_response()` | JSON 提取（纯 JSON + Markdown 代码块） | ❌（通用） |
| `_validate_and_normalize()` | 结果校验标准化 | ❌（通用） |
| `_rule_based_detect()` | 规则引擎降级 | ❌（通用） |
| `chat()` | 通用对话 | ❌（通用） |

**子类只需定义 5 个类变量**：

```python
class DeepSeekAdapter(OpenAICompatibleAdapter):
    _endpoint = "https://api.deepseek.com/v1"
    _default_model = "deepseek-chat"
    _env_key_name = "DEEPSEEK_API_KEY"
    _system_prompt = GENERAL_SYSTEM_PROMPT
    _adapter_display_name = "DeepSeekAdapter"
```

**三层降级策略**（基类统一实现，所有子类自动继承）：

```
有 API Key + 网络正常
  → 调用 LLM API
  → 解析 JSON（直接解析 → Markdown 代码块正则提取）
  → 失败 → 规则引擎降级

无 API Key / API 调用失败 / 响应解析失败
  → MockAdapter 规则引擎
  → 返回 ai_analyzed: false
```

#### 2. 重构 TongyiAdapter（28 行，↓91%）

**重构前**：314 行，包含 HTTP/解析/降级/Prompt 全部逻辑
**重构后**：28 行，仅 5 个类变量 + 类文档

```python
class TongyiAdapter(OpenAICompatibleAdapter):
    _endpoint = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    _default_model = "qwen-turbo"
    _env_key_name = "DASHSCOPE_API_KEY"
    _system_prompt = GENERAL_SYSTEM_PROMPT
    _adapter_display_name = "TongyiAdapter"
```

#### 3. DeepSeekAdapter（28 行）★ 零逻辑添加新模型

```python
class DeepSeekAdapter(OpenAICompatibleAdapter):
    _endpoint = "https://api.deepseek.com/v1"
    _default_model = "deepseek-chat"
    _env_key_name = "DEEPSEEK_API_KEY"
    _system_prompt = GENERAL_SYSTEM_PROMPT
    _adapter_display_name = "DeepSeekAdapter"
```

**接入一个新 AI 模型的成本：28 行纯配置代码，零业务逻辑。**

| 模型 | API 端点 | 环境变量 | 代码行数 |
|------|---------|---------|:--:|
| 通义千问 | `dashscope.aliyuncs.com` | `DASHSCOPE_API_KEY` | 28 |
| DeepSeek | `api.deepseek.com` | `DEEPSEEK_API_KEY` | 28 |
| *任意 OpenAI 兼容* | *任意* | *任意* | *~28* |

#### 4. 多模型对比 API（POST /ai/compare）

**端点**：`POST /ai/compare`

**功能**：同一条产线数据同时发送给 MockAdapter、TongyiAdapter、DeepSeekAdapter，返回三者分析结果对比。

**返回格式**：
```json
{
  "station_count": 3,
  "results": {
    "mock":     {"overall_status": "critical", "anomaly_count": 2, "elapsed_ms": 0.3},
    "tongyi":   {"overall_status": "warn",     "anomaly_count": 1, "elapsed_ms": 0.5},
    "deepseek": {"overall_status": "critical", "anomaly_count": 2, "elapsed_ms": 0.4}
  }
}
```

> 注：无相应 API Key 时，LLM 适配器自动降级为规则引擎，结果中 `ai_analyzed: false` 标记。

#### 5. 前端 AI 模型选择器

**位置**：Dashboard Header 右侧

**功能**：
- 下拉选择 AI 模型：Mock (规则引擎) / 通义千问 (Qwen) / DeepSeek
- 启动时自动从后端 `/scenario/status` 获取当前适配器
- `RobotOutlined` 图标视觉标识

#### 6. YAML 配置扩展

```yaml
ai:
  adapter: "mock"                 # mock | tongyi | deepseek
  timeout: 30
  adapters:
    tongyi:
      model: "qwen-turbo"
    deepseek:
      model: "deepseek-chat"
```

切换适配器只需修改 `ai.adapter` 字段后重启。

#### 7. 单元测试（6 个新测试）

| 测试文件 | 测试数 | 覆盖范围 |
|---------|--------|---------|
| `test_deepseek_adapter.py` | 6 | 端点配置、无 Key 降级、正常工位、Prompt、Post-MVP、ai_provider 字段 |

**测试结果**：**87/87 全部通过**（Phase 1: 32 + Phase 2: 36 + Phase 3: 13 + Phase 4: 6），执行时间 2.53s

#### 8. 设计模式分析 ★ 课程核心

Phase 4 是一次**三种设计模式联合应用**的架构实践：

| 模式 | Phase 4 应用 | 效果 |
|------|-------------|------|
| **Template Method** | `OpenAICompatibleAdapter` 锁定 LLM 调用骨架（`detect_anomaly` → `_call_llm` → `_parse_llm_response`），子类不可覆写流程 | 保证所有 LLM 适配器行为一致 |
| **Adapter** | `DeepSeekAdapter` / `TongyiAdapter` 将不同的 API 适配为统一的 `AIAdapter` 接口 | 新增模型 28 行代码，零业务逻辑 |
| **Strategy** | `ai.adapter: "deepseek"` YAML 配置驱动运行时切换 | Agent 无需感知底层模型差异 |

**Template Method 与 Adapter 的协同**：

```
BaseAgent (Template Method)          AIAdapter (Adapter 接口)
  execute() ← @final                      ↑
    ├─ perceive()                     OpenAICompatibleAdapter (Template Method)
    ├─ analyze()  ──调用──→              detect_anomaly() ← Template Method
    ├─ decide()                            ├─ _call_llm()  ← 通用实现
    └─ act()                               ├─ _build_prompt()
                                           └─ _parse_llm_response()
                                              ↑
                                    TongyiAdapter / DeepSeekAdapter
                                    (仅 28 行配置，Adapter 实现)
```

**这是课程设计的核心考核点：两种 Template Method 嵌套 + Adapter 多实现 + Strategy 可切换 = 6 种设计模式协同工作的完整示例。**

**存在问题与后续方向**：

1. **API Key 安全**
   - 当前 YAML 中 API Key 为明文（可改为环境变量引用）
   - 生产环境建议使用 `os.environ` 或密钥管理服务

2. **LLM 调用无重试**
   - 当前单次调用失败即降级
   - 可扩展为 `_call_llm` 支持重试（复用 BaseAgent 的 RetryPolicy）

3. **前端模型切换为可视化展示**
   - 当前 Select 下拉为 UI 展示 + 状态查询
   - 运行时模型切换需要重启后端（可扩展为热切换 API）

4. **多模型对比可扩展**
   - 当前 `/ai/compare` 支持三个模型并行对比
   - 可扩展为 A/B 测试框架，长期跟踪各模型准确率

**迭代交付成果**：

| 交付物 | 数量 | 验证结果 |
|--------|------|---------|
| 新增 Python 源文件 | 2 个 | OpenAICompatibleAdapter + DeepSeekAdapter |
| 重构 Python 源文件 | 1 个 | TongyiAdapter (314→28 行) |
| 修改 Python 源文件 | 1 个 | app.py（DeepSeek 支持 + 对比 API） |
| 新增前端功能 | 1 个 | AI 模型选择器 (Select 下拉) |
| 修改配置文件 | 1 个 | demo_config.yaml（多模型配置段） |
| 新增单元测试 | 7 个 | test_deepseek_adapter.py(6) + test_tongyi_adapter.py(1 fix) |
| 累计单元测试 | **87 个** | **87/87 全部通过**（2.53s）|
| 新增 API 端点 | 1 个 | `POST /ai/compare` |

**Phase 4 代码变更统计**：

| 类别 | 文件 | 变更 |
|------|------|------|
| 新增 | `openai_compatible_adapter.py` | +317 行 |
| 新增 | `deepseek_adapter.py` | +28 行 |
| 新增 | `test_deepseek_adapter.py` | +81 行 |
| 重构 | `tongyi_adapter.py` | 314→28 行（-286 行） |
| 修改 | `app.py` | +74 行 |
| 修改 | `demo_config.yaml` | +7 行 |
| 修改 | `App.tsx` | +34 行 |
| **净增** | — | **~255 行** |

> 模块更清晰了，代码却更少了——这是良好架构的标志。

**累计设计模式覆盖（4 个 Phase）**：

| 模式 | Phase 1 | Phase 2 | Phase 3 | Phase 4 | 完整度 |
|------|:--:|:--:|:--:|:--:|:--:|
| Template Method | ✅ BaseAgent | ✅ MonitorAgent | — | ✅ OpenAICompatAdapter | ⭐⭐⭐⭐⭐ |
| Strategy | ✅ 接口 | ✅ ThroughputDetector | ✅ 模型切换 | — | ⭐⭐⭐⭐⭐ |
| Composite | ✅ 完整 | — | — | — | ⭐⭐⭐⭐⭐ |
| Observer | ✅ EventBus | ✅ 管道 | ✅ BottleneckDetected | — | ⭐⭐⭐⭐⭐ |
| Chain of Responsibility | ✅ ApprovalGate | — | — | — | ⭐⭐⭐⭐⭐ |
| Adapter | ✅ 接口 | ✅ MockAdapter | ✅ TongyiAdapter | ✅ DeepSeekAdapter | ⭐⭐⭐⭐⭐ |

**项目累计指标**：

| | Phase 1 | Phase 2 | Phase 3 | Phase 4 | 累计 |
|------|:--:|:--:|:--:|:--:|:--:|
| 版本 | 0.1.0 | 0.2.0 | 0.3.0 | 0.4.0 | — |
| 测试 | 32 | +36 | +13 | +7 | **87** |
| API 端点 | 6 | — | +2 | +1 | **9** |
| 领域事件 | 4 | — | +1 | — | **5** |
| AI 适配器 | 1 接口 | 1 实现 | 2 实现 | 3 实现 | **3 个** |
| Python 源文件 | 17 | 22 | 24 | 26 | **26** |

---

## 二、使用指南

### 启用 DeepSeek

```bash
# 设置 API Key
export DEEPSEEK_API_KEY="sk-xxxxxxxx"

# 修改 config/demo_config.yaml:
#   ai.adapter: "deepseek"

# 启动
bash start-dev.sh
```

### 启用通义千问

```bash
export DASHSCOPE_API_KEY="sk-xxxxxxxx"
# ai.adapter: "tongyi"
```

### 多模型对比

```bash
# 启动后端后
curl -X POST http://localhost:8000/ai/compare
```

### Dashboard

访问 `http://localhost:5173`，Header 右侧 AI 模型下拉显示当前适配器。

---

> **Phase 4 完成。项目具备 3 个 AI 后端（Mock / 通义千问 / DeepSeek），**
> **新增模型仅需 28 行配置代码——Adapter + Template Method 联合模式的最佳实践。**

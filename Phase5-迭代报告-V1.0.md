# Phase 5 迭代报告 — V1.0 AI 可感知化增强

**项目名称**：AI Agent 工业生产流程智能优化与调度系统

**开发模式**：Vibe Coding AI 辅助沉浸式迭代开发

**开发核心**：AI 模型实时热切换、AI 来源全链路可追溯、流程优化建议生成、Dashboard AI 面板

**核心目标**：让 AI 的参与"看得见、用得着"——解决前序 Phase 中 AI 存在感低、演示效果弱的问题。

---

## 一、迭代日志

### 6.1 迭代 V5.0 AI 可感知化增强

**迭代周期**：2026-06-17（1 天）

**迭代目标**：
- AI 模型实时热切换（无需重启，前端 Select 联动后端）
- 全链路 AI 来源标记（告警事件 + 瓶颈事件携带 `aiProvider`/`aiAnalyzed`/`aiModel`）
- 流程优化建议生成（规则匹配 + LLM 生成双路径）
- Dashboard AI 面板（状态栏 + 告警 AI 标签 + 优化建议卡片）
- 提升演示可感知度（切换模型、观察 AI 分析、展示优化建议）

**本次开发内容**：

#### 1. AI 模型实时热切换（POST /ai/switch）

**之前**：切换 AI 模型需修改 `config/demo_config.yaml` + 重启后端。

**现在**：

```
前端 Select 选择 "DeepSeek"
  → POST /ai/switch {"adapter": "deepseek"}
  → 后端创建 DeepSeekAdapter 实例
  → 更新 MonitorAgent._ai_adapter 引用
  → 下一个 monitor_cycle 即使用新适配器
  → 前端显示 "AI 模型已切换至 DeepSeekAdapter"
  → AI 状态栏更新为 "AI 在线 — DeepSeekAdapter"
```

**关键代码**（app.py）：

```python
@app.post("/ai/switch")
async def switch_ai_model(request: dict):
    target = request.get("adapter", "mock")
    config_engine._config["ai"]["adapter"] = target
    new_adapter = _create_ai_adapter(config_engine, thresholds)
    _current_ai_adapter = new_adapter
    _monitor_agent._ai_adapter = new_adapter  # 实时生效
```

> 这是 Adapter + Strategy 联合模式的最佳演示：同一个 `AIAdapter` 接口，运行时替换实现。

#### 2. AI 来源全链路可追溯

**问题**：之前告警/瓶颈事件无法区分是 AI 分析还是规则触发的，Dashboard 看不出 AI 在参与。

**方案**：所有事件 Payload 新增 3 个字段：

| 字段 | 类型 | 含义 |
|------|------|------|
| `aiProvider` | string | 分析提供者（MockAdapter / TongyiAdapter / DeepSeekAdapter） |
| `aiAnalyzed` | boolean | AI 是否真正参与（true=LLM 调用成功，false=降级为规则） |
| `aiModel` | string | 具体模型名（qwen-turbo / deepseek-chat / rule-engine） |

**流经路径**：

```
AIAdapter.detect_anomaly()
  → anomaly_report { ai_provider, ai_analyzed, ai_model }
    → MonitorAgent.decide()
      → decision { ai_provider, ai_analyzed, ai_model }
        → MonitorAgent.act()
          → AnomalyDetected/BottleneckDetected payload
            → WebSocket → Dashboard
              → aiProviderTag() 组件渲染
```

#### 3. 流程优化建议生成

**之前**：`recommend_optimization()` 返回空占位。

**现在**：双路径

| 路径 | 触发条件 | 实现 |
|------|---------|------|
| **LLM 生成** | 有 API Key + 调用成功 | OpenAICompatibleAdapter 调用 /chat/completions 生成针对瓶颈根因的优化建议 |
| **规则匹配** | 无 API Key / 调用失败 | MockAdapter 基于 bottleneck.cause 关键词匹配预设建议库 |

**优化建议规则库**（mock_adapter.py）：

```python
SUGGESTIONS_LIBRARY = {
    "OEE": [
        "检查设备运行参数，确认是否存在非计划停机或微停",
        "分析设备综合效率损失来源，优先解决占比最大的损失",
        "建议安排预防性维护，减少非计划停机时间",
    ],
    "利用率": [...],
    "不良率": [...],
    "设备状态": [...],
    "吞吐量": [...],
}
```

**LLM Prompt**（openai_compatible_adapter.py）：

```
你是工业工程优化专家。以下工位被识别为产线瓶颈：
工位: ST-02
根因: OEE 偏低(56.7%)；不良率偏高(5.73%)
严重度: 42%
请给出 3 条具体、可操作的优化建议。
```

**MonitorAgent 调用时机**：`analyze()` 中，瓶颈检测完成后，为最严重的瓶颈调用 `recommend_optimization()`。

#### 4. Dashboard AI 面板

**新增 3 个可视化组件**：

| 组件 | 位置 | 功能 |
|------|------|------|
| **AI 状态栏** | 页面顶部 | Badge 显示 AI 在线/规则运行 + 当前模型 + 分析状态 |
| **告警 AI 标签** | 告警流每条左侧 | 🤖 AI 模型名 / ⚙️ 规则引擎 标签，区分分析来源 |
| **优化建议卡片** | 瓶颈卡片内嵌 | 黄色背景 + 💡 图标，展示 3 条优化建议 |

**AI 状态栏示例**：

```
● AI 在线 — DeepSeekAdapter  |  DeepSeek  |  ⚡ AI 增强分析
```

**告警 AI 标签示例**：

```
🤖 DeepSeekAdapter | critical | ST-02 | OEE=56.7% 低于临界阈值 70%
⚙️ 规则引擎      | warn     | ST-03 | OEE=82.0% 低于预警阈值 85%
```

**模型选择器升级**：

- 点击下拉切换时自动调用 `POST /ai/switch`
- 切换中显示 loading 状态
- 成功后弹出 message 提示 `AI 模型已切换至 DeepSeekAdapter（deepseek-chat）`
- 状态栏实时更新

#### 5. 代码变更统计

| 文件 | 变更 | 说明 |
|------|------|------|
| `app.py` | +38 行 | `/ai/switch` 端点、版本 0.5.0 |
| `monitor_agent.py` | +35 行 | AI 信息透传 + optimize 调用 + 优化建议流 |
| `mock_adapter.py` | +55 行 | `recommend_optimization` + 建议规则库 |
| `openai_compatible_adapter.py` | +58 行 | `recommend_optimization` LLM 实现 |
| `App.tsx` | +116 行 | AI 状态栏 + 模型热切换 + 告警AI标签 + 优化建议卡片 |
| `bottleneck-store.ts` | +5 行 | 新增 aiProvider/aiAnalyzed/optimizations 字段 |
| `alert-store.ts` | +5 行 | 新增 aiProvider/aiAnalyzed/aiModel 字段 |
| **合计** | **~312 行** | 7 文件 |

#### 6. 测试结果

**87/87 全部通过**（Phase 1: 32 + Phase 2: 36 + Phase 3: 13 + Phase 4: 6，Phase 5 无新增破坏性变更）

端到端验证：

```
=== MockAdapter 优化建议 ===
  success=True
  ai_provider=MockAdapter
  optimizations=['检查设备运行参数...', '分析设备综合效率损失...', '建议安排预防性维护...']
  Bottleneck event aiProvider=MockAdapter ✓
  Anomaly event aiProvider=MockAdapter ✓

=== DeepSeekAdapter 降级 + 优化建议 ===
  ai_provider=DeepSeekAdapter
  optimization suggestions: 3 ✓

=== 热切换 API ===
  POST /ai/switch OK
  POST /scenario/switch OK
  GET /scenario/status OK
```

---

## 二、Phase 5 演示验收清单

启动 `bash start-dev.sh` 后，打开 `http://localhost:5173`：

| # | 演示点 | 预期效果 |
|---|--------|---------|
| 1 | Dashboard 加载 | 指标表 + 瓶颈卡片 + AI 状态栏 + 告警流，四项俱全 |
| 2 | AI 状态栏 | 显示 "规则引擎运行中" + 提示设置 API Key |
| 3 | 瓶颈卡片 | 显示瓶颈工位（红色 Tag）+ 严重度进度条 + 根因 + AI 优化建议（黄色卡片） |
| 4 | 告警流 AI 标签 | 每条告警前有 "规则引擎" 或 "AI 模型名" 标签 |
| 5 | 模型切换 | Header 右侧 Select → 选 "通义千问" → 弹出提示 "AI 模型已切换" → 状态栏更新 |
| 6 | 场景切换 | `curl -X POST localhost:8000/scenario/switch -d '{"profile":"normal-operation"}'` → 告警消失，瓶颈卡片变 "暂无瓶颈" |
| 7 | AI 对比 | `curl -X POST localhost:8000/ai/compare` → 返回 mock/tongyi/deepseek 三方对比结果 |

---

## 三、项目最终状态

| 维度 | 数值 |
|------|------|
| **版本** | 0.5.0 |
| **Git 提交** | 5 次（Phase 1→5） |
| **测试** | 87 全部通过 |
| **Python 源文件** | 26 个 |
| **前端文件** | 7 个（含 4 个 Store） |
| **API 端点** | 10 个 |
| **领域事件** | 5 种 |
| **设计模式** | 6 种（Template Method / Strategy / Composite / Observer / Chain of Responsibility / Adapter） |
| **AI 适配器** | 3 个（Mock / Tongyi / DeepSeek） |
| **迭代报告** | 5 份（Phase 1→5） |

### 累计设计模式覆盖（终版）

| 模式 | 文件 | 核心约束 | Phase |
|------|------|---------|:--:|
| **Template Method** | `base_agent.py` | `@final execute()` 锁定生命周期 | P1 |
| **Template Method** | `openai_compatible_adapter.py` | `detect_anomaly()` 锁定 LLM 调用流程 | P4 |
| **Strategy** | `strategies/bottleneck/` + `throughput_detector.py` | `IBottleneckDetectionStrategy` 接口 | P2 |
| **Strategy** | `app.py` `_create_ai_adapter()` | YAML 驱动 AI 模型切换 | P3/P5 |
| **Composite** | `production_node.py` | 树形聚合（串联 min / 并联 sum） | P1 |
| **Observer** | `event_bus.py` + `domain_events.py` | 发布-订阅 + subscribe/unsubscribe | P1/P2/P3 |
| **Chain of Responsibility** | `approval_gate.py` | 五维度评分 → 自动/人工分流 | P1 |
| **Adapter** | `ai/` 目录 | Mock(231行) / Tongyi(28行) / DeepSeek(28行) | P2/P3/P4 |

### Dashboard 演进

```
Phase 2:           Phase 3:              Phase 5:
指标表             瓶颈卡片              AI 状态栏
告警流             指标表                瓶颈卡片 + AI 优化建议
                   告警流                指标表
                                        告警流（AI 来源标记）
                                        Header: AI 模型热切换
```

---

> **Phase 5 完成。项目的 AI 参与从此"可视化、可交互、可追溯"——**
> **这是 Vibe Coding + 设计模式治理的最佳实践成果。**

# Phase 1 迭代报告 — V1.0 基础搭建阶段

**项目名称**：AI Agent 工业生产流程智能优化与调度系统

**开发模式**：Vibe Coding AI 辅助沉浸式迭代开发

**开发核心**：增量开发、持续重构、设计模式落地、模块解耦优化

---

## 一、迭代日志

### 2.1 迭代 V1.0 基础搭建阶段

**迭代周期**：2026-06-05 ～ 2026-06-06（2 天）

**迭代目标**：
- 搭建前后端项目骨架，完成开发环境配置
- 落地 5 种设计模式的核心抽象（Template Method · Strategy · Composite · Observer · Chain of Responsibility）
- 实现 MVP 领域模型与基础设施层
- 编写单元测试覆盖核心模块
- 确保后端可启动、前端可构建、一键脚本可运行

**本次开发内容**：

#### 1. 开发环境搭建
- 安装 pipx 1.14.0 + Poetry 2.4.1 包管理工具
- 安装 Python 后端依赖：FastAPI 0.136.3、Uvicorn 0.49.0、PyYAML 6.0.3、Pydantic 2.13.4、APScheduler 3.11.2
- 安装开发依赖：pytest 9.0.3、pytest-asyncio 1.4.0、structlog 25.5.0
- 安装前端依赖：React 19、TypeScript 5.x、Vite 8.x、Ant Design 5、Zustand 5.x、dayjs
- 配置 VS Code 默认终端为 Git Bash
- 配置 `~/.bashrc` 自动加载 Poetry/Python 工具链 PATH
- 创建项目级 `.vscode/settings.json` 终端配置

#### 2. 后端包结构重构
- 从 Poetry 默认 `src/backend/` 重构为架构文档附录 B 定义的分层结构：
  ```
  src/
  ├── domain/        # 领域层：entities, nodes, events, metrics, value_objects
  ├── agents/        # Agent 层：BaseAgent, AgentContext, ApprovalGate
  ├── strategies/    # 策略层：bottleneck 接口
  ├── infrastructure/# 基础设施层：event_bus, persistence, config, ai, datasource
  ├── api/           # 表示层：routes, websocket, schemas, middleware
  └── utils/
  ```
- 更新 `pyproject.toml` 包注册配置（6 个独立包）

#### 3. 领域层实现（4 个核心文件）
| 文件 | 设计模式 | 行数 |
|------|---------|------|
| `domain/value_objects/metrics_snapshot.py` | 不可变值对象（dataclass frozen） | ~35 |
| `domain/metrics/baseline.py` | 统计计算工具类 | ~40 |
| `domain/events/domain_events.py` | Observer 事件载体 | ~45 |
| `domain/nodes/production_node.py` | **Composite 模式**：ProductionNode(ABC) → CompositeNode + WorkStationNode | ~190 |
| `domain/entities/order_and_task.py` | 实体骨架（Post-MVP 扩展） | ~35 |

**Composite 模式指标聚合规则**：
- 串联产线 throughput = **min**（最慢工位决定产能）
- 车间/工厂 throughput = **sum**（并联产能之和）
- OEE = **avg**（简单平均）
- 不良率 = **weighted avg**（按 throughput 加权）
- WIP = **sum**（在制品总量）

#### 4. 基础设施层实现（5 个核心文件）
| 文件 | 设计模式 | 行数 |
|------|---------|------|
| `infrastructure/event_bus/event_bus.py` | **Observer 模式**：内存发布-订阅，`subscribe()` 返回 unsubscribe，`publish()` async 分发 | ~85 |
| `infrastructure/persistence/in_memory_store.py` | Repository 接口风格，泛型 `InMemoryStore[T]`，保留最近 1000 条时序 | ~55 |
| `infrastructure/config/config_engine.py` | `yaml.safe_load()` + 链式取值 `get(*keys)` | ~40 |
| `infrastructure/ai/base_adapter.py` | **Adapter 模式**：AIAdapter ABC，5 个抽象方法 | ~55 |
| `infrastructure/datasource/base.py` | **Adapter 模式**：DataSource ABC，3 个抽象方法 | ~25 |

#### 5. Agent 层实现（3 个核心文件）
| 文件 | 设计模式 | 行数 |
|------|---------|------|
| `agents/base_agent.py` | **Template Method 模式**：`@final execute()` 锁定生命周期，4 个 `@abstractmethod` 槽位，3 个钩子 | ~175 |
| `agents/agent_context.py` | Pydantic 模型，TriggerType 枚举 | ~25 |
| `agents/approval_gate.py` | **Chain of Responsibility 模式**：RiskAssessor 五维度评分 + ApprovalGate 自动审批 | ~150 |

**Template Method 生命周期骨架**（不可覆写）：
```
perceive() → [审计] → analyze() → [审计+重试]
→ decide() → [审计+重试] → ApprovalGate.review() → act() → [审计] → reflect()
```

内建能力：RetryPolicy（指数退避 max_retries=2）、动态超时分配、CancelledError 保护、审计追踪。

#### 6. 策略层实现（1 个文件）
| 文件 | 设计模式 | 行数 |
|------|---------|------|
| `strategies/bottleneck/base.py` | **Strategy 模式**：IBottleneckDetectionStrategy ABC，`detect()` + `rank()` | ~30 |

#### 7. API 层实现（2 个文件）
| 文件 | 内容 |
|------|------|
| `app.py` | FastAPI 应用工厂：CORS 中间件、EventBus 单例、lifespan 管理、`/health` 端点、`/ws` WebSocket 端点（EventBus → 前端桥接） |
| `main.py` | 启动入口，`sys.path` 修复，`create_app()` 调用 |

#### 8. 配置与测试（4 个文件）
| 文件 | 内容 |
|------|------|
| `config/demo_config.yaml` | MVP 演示配置：3 工位产线拓扑、监控阈值、模拟器参数（bottleneck-scenario）、AI 适配器选择 |
| `tests/unit/test_composite_node.py` | **13 个测试**：叶子节点/组合节点/指标聚合规则/树递归/边界条件 |
| `tests/unit/test_event_bus.py` | **8 个测试**：发布订阅/unsubscribe/通配符/多订阅者/错误隔离/事件存储/类型过滤 |
| `tests/unit/test_base_agent.py` | **11 个测试**：生命周期/审计追踪/重试策略/审批门/错误处理/RetryPolicy 数学 |

#### 9. 前端骨架（5 个文件）
| 文件 | 内容 |
|------|------|
| `App.tsx` | MVP Dashboard 单页：Ant Design Layout + 工位指标 Table + 实时告警 Timeline |
| `hooks/useWebSocket.ts` | WebSocket Hook：`subscribe()` 返回 unsubscribe，断线指数退避重连 |
| `stores/metrics-store.ts` | Zustand 指标状态管理 |
| `stores/alert-store.ts` | Zustand 告警状态管理（含 dismissAlert） |
| `index.css` + `App.css` | 全局样式精简 |

#### 10. 一键启动脚本（3 个文件）
| 文件 | 功能 |
|------|------|
| `start-dev.sh` | 项目根目录一键启动（同时启动后端 + 前端） |
| `backend/start.sh` | 后端独立启动（激活 .venv + uvicorn） |
| `frontend/start.sh` | 前端独立启动（npm install 检查 + vite dev） |

**存在问题与缺陷**：

1. **Python 虚拟环境混乱**
   - Poetry 与手动 venv 冲突：Poetry 的 `virtualenvs.in-project` 配置与实际 `.venv` 不同步
   - 系统 Python 3.14 被 Poetry 识别为 virtualenv，导致 `poetry run` 行为异常
   - **解决方案**：放弃 `poetry run`，使用 `source .venv/Scripts/activate` + 直接运行 Python 命令；Poetry 仅用于依赖锁定（`poetry.lock`）

2. **npm 缓存权限问题**
   - 全局 npm cache 位于 `C:\Program Files\nodejs\node_cache\`，需管理员权限
   - **解决方案**：`npm config set cache ~/.npm-cache` 迁移到用户目录

3. **Python 模块导入路径问题**
   - `src/` 子包（domain/infrastructure/agents 等）不在 Python path 上
   - 导致 `ModuleNotFoundError: No module named 'app'` 和 `No module named 'infrastructure'`
   - **解决方案**：在 `main.py` 入口添加 `sys.path.insert(0, str(Path(__file__).parent))`

4. **Git Bash 无法直接调用 Windows exe 包装脚本**
   - `poetry run uvicorn` 报错 `'uvicorn' 不是内部或外部命令`
   - **解决方案**：使用 `python -m uvicorn` 代替直接调用 exe

5. **Poetry PATH 不持久化**
   - 每次新建终端需手动 `export PATH="$HOME/.local/bin:$PATH"`
   - **解决方案**：写入 `~/.bashrc`，VS Code 配置 Git Bash 使用 `--login` 参数

6. **前端 Dashboard 无实时数据**
   - Phase 1 仅完成骨架，ProductionSimulator 和 MonitorAgent 未实现
   - Dashboard 显示"等待数据..."和"暂无告警"
   - **影响**：前后端 WebSocket 连通但数据管道未接入——Phase 2 解决

**迭代交付成果**：

| 交付物 | 数量 | 验证结果 |
|--------|------|---------|
| 后端 Python 源文件 | 17 个（含 __init__.py） | 全部可导入 |
| 前端 TypeScript 源文件 | 5 个（App + 2 Store + 1 Hook + main） | `npm run build` 通过 |
| 单元测试 | **32 个**（3 文件） | **32/32 全部通过**（2.35s） |
| YAML 配置 | 1 个 | 加载正常 |
| 一键启动脚本 | 3 个 | 后端 /health 返回 `{"status":"ok"}` |
| 设计模式落地 | **5 种** | Template Method · Strategy · Composite · Observer · Chain of Responsibility |
| API 端点 | 6 条路由 | `/health`, `/ws`, `/docs`, `/redoc`, `/openapi.json` |
| 项目配置文件 | 4 个 | pyproject.toml, tsconfig.json, vite.config.ts, .vscode/settings.json |

**设计模式覆盖矩阵**：

| 模式 | 应用位置 | 关键约束 | 代码行数 |
|------|---------|---------|---------|
| **Template Method** | `agents/base_agent.py` | `@final execute()` 锁定骨架，4 个抽象槽位 | ~175 |
| **Strategy** | `strategies/bottleneck/base.py` | 接口抽象 + 注册表预留 | ~30 |
| **Composite** | `domain/nodes/production_node.py` | 统一接口 + 递归聚合 + 层级差异封装 | ~190 |
| **Observer** | `infrastructure/event_bus/event_bus.py` | 发布-订阅解耦 + `*` 通配符 + 异步分发 | ~85 |
| **Chain of Responsibility** | `agents/approval_gate.py` | RiskAssessor 五维度评分 → 自动/人工分流 | ~150 |

**验证命令**：
```bash
# 单元测试
cd backend && source .venv/Scripts/activate && pytest tests/unit/ -v

# 后端启动
cd backend && bash start.sh

# 前端构建
cd frontend && npm run build
```

---

> **下一步**：进入 Phase 2（监控 Agent + 模拟器），实现 MonitorAgent + MockAdapter + ProductionSimulator + ThroughputDetector，完成端到端数据闭环。

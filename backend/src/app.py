"""FastAPI 应用工厂。

创建和配置 FastAPI 实例: CORS、路由注册、WebSocket、lifespan。
"""

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from infrastructure.event_bus.event_bus import EventBus


# ============================================================
#  全局单例（应用级）
# ============================================================

# EventBus 全局实例 —— Agent、WebSocket、Dashboard 共享
event_bus = EventBus()


# ============================================================
#  Lifespan
# ============================================================

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """应用生命周期管理。

    启动: 加载配置、初始化连接
    关闭: 清理资源
    """
    # —— 启动 ——
    # Post-MVP: 初始化 APScheduler、启动 ProductionSimulator
    import logging
    logging.basicConfig(level=logging.INFO)
    logging.getLogger(__name__).info("App starting...")

    yield

    # —— 关闭 ——
    logging.getLogger(__name__).info("App shutting down...")


# ============================================================
#  应用工厂
# ============================================================

def create_app() -> FastAPI:
    """创建并配置 FastAPI 应用。"""
    app = FastAPI(
        title="AI Agent 工业生产优化系统",
        description="MVP — MonitorAgent + MockAdapter + Dashboard",
        version="0.1.0",
        lifespan=lifespan,
    )

    # CORS —— 允许前端开发服务器
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://localhost:3000"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 注入 event_bus 到 app.state
    app.state.event_bus = event_bus

    # —— 注册路由 ——
    @app.get("/health")
    async def health_check():
        """健康检查端点。"""
        return {"status": "ok", "version": "0.1.0"}

    # —— WebSocket 端点 ——
    from fastapi import WebSocket, WebSocketDisconnect
    import json
    import logging
    logger = logging.getLogger(__name__)

    @app.websocket("/ws")
    async def websocket_endpoint(ws: WebSocket):
        """WebSocket 端点 —— 将 EventBus 事件桥接至前端。

        前端连接后，通过 subscribe 注册事件类型，
        EventBus 发布事件时自动推送给匹配的前端客户端。
        """
        await ws.accept()
        logger.info("WebSocket client connected")

        # 注册 EventBus 订阅: 将所有事件推送给前端
        async def forward_to_client(event):
            try:
                await ws.send_json({
                    "type": event.event_type,
                    "payload": {
                        "event_id": event.event_id,
                        "source": event.source,
                        "severity": event.severity,
                        **event.payload,
                    },
                })
            except Exception:
                pass  # 客户端断开时忽略

        unsub = event_bus.subscribe("*", forward_to_client)

        try:
            # 保持连接，等待客户端消息
            while True:
                data = await ws.receive_text()
                # 客户端可发送 {"action": "subscribe", "eventType": "..."} 等
                logger.debug("WS message: %s", data)
        except WebSocketDisconnect:
            logger.info("WebSocket client disconnected")
        finally:
            unsub()

    return app

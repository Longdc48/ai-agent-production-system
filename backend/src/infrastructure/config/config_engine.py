"""配置引擎 —— MVP 使用 yaml.safe_load 加载扁平 YAML。

Post-MVP 扩展: Pydantic 校验 + ConfigWatcher 热加载 + 分层配置。
"""

from pathlib import Path

import yaml


class ConfigEngine:
    """MVP 配置加载器 —— 一行 yaml.safe_load()。

    使用示例:
        engine = ConfigEngine()
        config = engine.load("config/demo_config.yaml")
        print(config["factory"]["name"])
    """

    def __init__(self) -> None:
        self._config: dict = {}
        self._path: Path | None = None

    def load(self, path: str | Path) -> dict:
        """加载 YAML 配置文件并缓存在内存中。"""
        self._path = Path(path)
        with open(self._path, encoding="utf-8") as f:
            self._config = yaml.safe_load(f) or {}
        return self._config

    @property
    def config(self) -> dict:
        return self._config

    def get(self, *keys: str, default=None):
        """链式取值: engine.get("monitor", "thresholds", "oee_warn")"""
        node = self._config
        for key in keys:
            if isinstance(node, dict):
                node = node.get(key)
            else:
                return default
            if node is None:
                return default
        return node

"""FastAPI 启动入口。

运行: cd backend && source .venv/Scripts/activate && uvicorn src.main:app --reload
"""

import sys
from pathlib import Path

# 确保 src/ 下的所有包可导入
sys.path.insert(0, str(Path(__file__).parent))

from app import create_app  # noqa: E402

app = create_app()

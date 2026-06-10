"""启动脚本"""
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "api":
        # 启动 FastAPI 后端
        subprocess.run([
            sys.executable, "-m", "uvicorn",
            "backend.app.main:app",
            "--reload", "--host", "0.0.0.0", "--port", "8000"
        ], cwd=str(PROJECT_ROOT))
    else:
        # 启动 Streamlit 前端
        subprocess.run([
            sys.executable, "-m", "streamlit", "run",
            "frontend/app.py",
            "--server.port", "8501",
            "--server.headless", "true",
        ], cwd=str(PROJECT_ROOT))


if __name__ == "__main__":
    main()

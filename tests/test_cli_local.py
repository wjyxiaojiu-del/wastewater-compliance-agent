"""地方标准 CLI 测试"""
import subprocess
import sys
import os
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).parent.parent
CLI_PATH = PROJECT_ROOT / "cli.py"


def run_cli(*args: str) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run(
        [sys.executable, str(CLI_PATH), *args],
        capture_output=True,
        text=True,
        cwd=str(PROJECT_ROOT),
        env=env,
        encoding="utf-8",
        errors="replace",
    )


class TestAddLocalHelp:
    """add-local 帮助信息"""

    def test_help_exits_zero(self):
        result = run_cli("add-local", "--help")
        assert result.returncode == 0
        assert "list" in result.stdout
        assert "show" in result.stdout
        assert "add" in result.stdout


class TestAddLocalList:
    """add-local list 子命令"""

    def test_list_returns_standards(self):
        result = run_cli("add-local", "list")
        assert result.returncode == 0
        # 应该列出已有的地方标准
        assert "浙江" in result.stdout or "DB33" in result.stdout

    def test_list_json_format(self):
        import json
        result = run_cli("add-local", "list", "--format", "json")
        assert result.returncode == 0
        output = result.stdout.strip()
        if output:
            data = json.loads(output)
            assert isinstance(data, list)


class TestAddLocalShow:
    """add-local show 子命令"""

    def test_show_existing(self):
        result = run_cli("add-local", "show", "--province", "浙江")
        assert result.returncode == 0
        assert "浙江" in result.stdout

    def test_show_nonexistent(self):
        result = run_cli("add-local", "show", "--province", "不存在的省")
        assert result.returncode == 1
        assert "未找到" in result.stdout or "不存在" in result.stdout

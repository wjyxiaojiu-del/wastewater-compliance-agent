"""CLI 入口框架测试"""
import subprocess
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).parent.parent
CLI_PATH = PROJECT_ROOT / "cli.py"


def run_cli(*args: str) -> subprocess.CompletedProcess:
    """辅助函数：运行 CLI 并返回结果"""
    import os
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


class TestCLIHelp:
    """CLI 帮助信息测试"""

    def test_main_help_exits_zero(self):
        """python cli.py --help 应成功退出并显示帮助"""
        result = run_cli("--help")
        assert result.returncode == 0
        assert "validate" in result.stdout
        assert "fetch" in result.stdout

    def test_validate_help_exits_zero(self):
        """python cli.py validate --help 应成功退出"""
        result = run_cli("validate", "--help")
        assert result.returncode == 0

    def test_fetch_help_exits_zero(self):
        """python cli.py fetch --help 应成功退出"""
        result = run_cli("fetch", "--help")
        assert result.returncode == 0

    def test_add_local_help_exits_zero(self):
        """python cli.py add-local --help 应成功退出"""
        result = run_cli("add-local", "--help")
        assert result.returncode == 0

    def test_add_permit_help_exits_zero(self):
        """python cli.py add-permit --help 应成功退出"""
        result = run_cli("add-permit", "--help")
        assert result.returncode == 0


class TestCLIValidate:
    """validate 子命令测试"""

    def test_validate_runs_without_error(self):
        """validate 子命令应能正常运行（即使发现问题也不崩溃）"""
        result = run_cli("validate")
        # 应该成功退出或以校验失败码退出（非崩溃）
        assert result.returncode in (0, 1)
        # 应有输出
        assert len(result.stdout) > 0 or len(result.stderr) > 0

    def test_validate_json_output(self):
        """validate --format json 应输出合法 JSON"""
        import json
        result = run_cli("validate", "--format", "json")
        assert result.returncode in (0, 1)
        # 尝试解析 JSON 输出
        output = result.stdout.strip()
        if output:
            data = json.loads(output)
            assert isinstance(data, dict)


class TestCLIUnknownCommand:
    """未知子命令处理"""

    def test_unknown_command_exits_nonzero(self):
        """未知子命令应退出码非 0"""
        result = run_cli("nonexistent-command")
        assert result.returncode != 0

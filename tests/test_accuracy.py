"""数值准确性校验测试"""
import json
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))

from validators.accuracy import (
    compare_limits,
    validate_accuracy,
    _extract_local_limits,
)


class TestExtractLocalLimits:
    """本地限值提取测试"""

    def test_extracts_from_grade_limits(self):
        """应从 grade_limits 中提取所有限值"""
        data = {
            "standard_id": "TEST-001",
            "grade_limits": {
                "一级标准": {
                    "COD": {"value": 50, "unit": "mg/L"},
                    "BOD5": {"value": 10, "unit": "mg/L"},
                    "pH": {"min": 6, "max": 9},
                }
            },
        }
        limits = _extract_local_limits(data)
        assert "一级标准/COD" in limits
        assert limits["一级标准/COD"] == 50.0
        assert "一级标准/BOD5" in limits
        assert limits["一级标准/BOD5"] == 10.0
        # pH 范围值不提取
        assert "一级标准/pH" not in limits

    def test_handles_string_values(self):
        """应能处理字符串格式的限值"""
        data = {
            "standard_id": "TEST-001",
            "grade_limits": {
                "一级标准": {
                    "COD": "50",
                }
            },
        }
        limits = _extract_local_limits(data)
        assert limits["一级标准/COD"] == 50.0

    def test_skips_unparseable(self):
        """无法解析的值应跳过"""
        data = {
            "standard_id": "TEST-001",
            "grade_limits": {
                "一级标准": {
                    "COD": "abc",
                }
            },
        }
        limits = _extract_local_limits(data)
        assert "一级标准/COD" not in limits


class TestCompareLimits:
    """限值对比测试"""

    def test_identical_limits_no_diff(self):
        """相同限值应无差异"""
        local = {"一级标准/COD": 50.0, "一级标准/BOD5": 10.0}
        fetched = {"一级标准/COD": 50.0, "一级标准/BOD5": 10.0}
        diffs = compare_limits(local, fetched)
        assert len(diffs) == 0

    def test_different_value_detected(self):
        """不同限值应被检测到"""
        local = {"一级标准/COD": 50.0}
        fetched = {"一级标准/COD": 60.0}
        diffs = compare_limits(local, fetched)
        assert len(diffs) == 1
        assert diffs[0]["local"] == 50.0
        assert diffs[0]["fetched"] == 60.0

    def test_missing_in_fetched(self):
        """本地有但抓取没有的应标记"""
        local = {"一级标准/COD": 50.0, "一级标准/BOD5": 10.0}
        fetched = {"一级标准/COD": 50.0}
        diffs = compare_limits(local, fetched)
        assert any("BOD5" in d["key"] for d in diffs)
        assert any(d["type"] == "missing_fetched" for d in diffs)

    def test_missing_in_local(self):
        """抓取有但本地没有的应标记"""
        local = {"一级标准/COD": 50.0}
        fetched = {"一级标准/COD": 50.0, "一级标准/BOD5": 10.0}
        diffs = compare_limits(local, fetched)
        assert any("BOD5" in d["key"] for d in diffs)
        assert any(d["type"] == "missing_local" for d in diffs)

    def test_tolerance_small_diff_ignored(self):
        """微小差异（容差内）应忽略"""
        local = {"一级标准/COD": 50.0}
        fetched = {"一级标准/COD": 50.001}  # 差异极小
        diffs = compare_limits(local, fetched, tolerance=0.01)
        assert len(diffs) == 0

    def test_empty_inputs(self):
        """两个都空应返回空差异；一方有数据应标记缺失"""
        assert compare_limits({}, {}) == []
        # 本地有但抓取没有 → 应标记 missing_fetched
        diffs = compare_limits({"a": 1.0}, {})
        assert len(diffs) == 1
        assert diffs[0]["type"] == "missing_fetched"
        # 抓取有但本地没有 → 应标记 missing_local
        diffs = compare_limits({}, {"a": 1.0})
        assert len(diffs) == 1
        assert diffs[0]["type"] == "missing_local"


class TestValidateAccuracy:
    """准确性校验集成测试"""

    def test_no_llm_returns_skipped(self):
        """skip_fetch=True 时应返回 INFO 提示"""
        with patch("validators.accuracy._fetch_all_standards", return_value={}):
            result = validate_accuracy(skip_fetch=True)
            assert result["error_count"] == 0
            assert any(i["level"] == "INFO" and "跳过" in i["message"] for i in result["issues"])

    def test_compare_with_mock_data(self):
        """用 mock 数据测试对比逻辑"""
        mock_fetched = {
            "GB8978-1996": {
                "standard_id": "GB8978-1996",
                "standard_name": "污水综合排放标准",
                "grade_limits": {
                    "一级标准": {
                        "COD": {"value": 100, "unit": "mg/L"},
                        "BOD5": {"value": 20, "unit": "mg/L"},
                    }
                },
            }
        }
        with patch("validators.accuracy._fetch_all_standards", return_value=mock_fetched):
            result = validate_accuracy(skip_fetch=True)
            # 应该有结果
            assert "issues" in result
            assert "checked_count" in result

    def test_result_structure(self):
        """返回结果应包含必要字段"""
        with patch("validators.accuracy._fetch_all_standards", return_value={}):
            result = validate_accuracy(skip_fetch=True)
            assert "error_count" in result
            assert "warning_count" in result
            assert "issues" in result
            assert "checked_count" in result

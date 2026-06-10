"""校验模块单元测试"""
import json
import tempfile
from pathlib import Path

import pytest
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))

from validators.structure import validate_structure, _validate_single_standard, _check_limit_format
from validators.completeness import validate_completeness, _check_standard_completeness
from validators.cross_check import validate_cross_check, _extract_numeric_limit, _check_intra_standard


# =====================================================================
# 结构一致性校验
# =====================================================================

class TestStructureValidator:
    """结构一致性校验测试"""

    def test_valid_standard_passes(self):
        """合法标准应无 ERROR"""
        data = {
            "standard_id": "TEST-001",
            "standard_name": "测试标准",
            "grade_limits": {
                "一级标准": {
                    "COD": {"value": 50, "unit": "mg/L"},
                    "pH": {"min": 6, "max": 9, "unit": "-"},
                }
            },
        }
        issues = _validate_single_standard(data, "test.json")
        errors = [i for i in issues if i["level"] == "ERROR"]
        assert len(errors) == 0

    def test_missing_required_field(self):
        """缺少必须字段应报 ERROR"""
        data = {"standard_name": "测试标准"}  # 缺 standard_id 和 grade_limits
        issues = _validate_single_standard(data, "test.json")
        errors = [i for i in issues if i["level"] == "ERROR"]
        assert any("standard_id" in e["message"] for e in errors)
        assert any("grade_limits" in e["message"] for e in errors)

    def test_grade_limits_wrong_type(self):
        """grade_limits 非 dict 应报 ERROR"""
        data = {
            "standard_id": "TEST-001",
            "standard_name": "测试标准",
            "grade_limits": "not a dict",
        }
        issues = _validate_single_standard(data, "test.json")
        errors = [i for i in issues if i["level"] == "ERROR"]
        assert any("grade_limits" in e["message"] for e in errors)

    def test_pollutant_limit_missing_value(self):
        """常规污染物缺少 value 应报 WARNING"""
        data = {
            "standard_id": "TEST-001",
            "standard_name": "测试标准",
            "grade_limits": {
                "一级标准": {
                    "COD": {"unit": "mg/L"},  # 缺 value
                }
            },
        }
        issues = _validate_single_standard(data, "test.json")
        warnings = [i for i in issues if i["level"] == "WARNING"]
        assert any("value" in w["message"] for w in warnings)

    def test_pollutant_limit_non_numeric_value(self):
        """value 非数值应报 ERROR"""
        data = {
            "standard_id": "TEST-001",
            "standard_name": "测试标准",
            "grade_limits": {
                "一级标准": {
                    "COD": {"value": "abc", "unit": "mg/L"},
                }
            },
        }
        issues = _validate_single_standard(data, "test.json")
        errors = [i for i in issues if i["level"] == "ERROR"]
        assert any("数值" in e["message"] for e in errors)

    def test_ph_range_format(self):
        """pH 范围格式应通过"""
        limit = {"min": 6, "max": 9, "unit": "-"}
        issues = []
        _check_limit_format(issues, "test.json", "一级标准", "pH", limit)
        errors = [i for i in issues if i["level"] == "ERROR"]
        assert len(errors) == 0

    def test_string_limit_parsing(self):
        """可解析的字符串限值应通过"""
        limit = "50"
        issues = []
        _check_limit_format(issues, "test.json", "一级标准", "COD", limit)
        errors = [i for i in issues if i["level"] == "ERROR"]
        assert len(errors) == 0

    def test_unparseable_string_limit(self):
        """不可解析的字符串限值应报 WARNING"""
        limit = "abc"
        issues = []
        _check_limit_format(issues, "test.json", "一级标准", "COD", limit)
        warnings = [i for i in issues if i["level"] == "WARNING"]
        assert len(warnings) > 0

    def test_real_standards_no_errors(self):
        """真实标准数据应无 ERROR（WARNING 可接受）"""
        result = validate_structure()
        assert result["error_count"] == 0, (
            f"真实标准有 {result['error_count']} 个 ERROR: "
            + str([i["message"] for i in result["issues"] if i["level"] == "ERROR"])
        )

    def test_json_format_output(self):
        """JSON 格式输出应可解析"""
        result = validate_structure()
        json_str = json.dumps(result, ensure_ascii=False)
        parsed = json.loads(json_str)
        assert "error_count" in parsed


# =====================================================================
# 完整性检查
# =====================================================================

class TestCompletenessValidator:
    """完整性检查测试"""

    def test_full_standard_passes(self):
        """覆盖所有基础污染物的标准应无 ERROR"""
        data = {
            "standard_name": "测试标准",
            "standard_id": "TEST-001",
            "grade_limits": {
                "一级标准": {
                    "COD": {"value": 50, "unit": "mg/L"},
                    "BOD5": {"value": 10, "unit": "mg/L"},
                    "SS": {"value": 10, "unit": "mg/L"},
                    "NH3-N": {"value": 5, "unit": "mg/L"},
                    "TP": {"value": 0.5, "unit": "mg/L"},
                    "TN": {"value": 15, "unit": "mg/L"},
                    "pH": {"min": 6, "max": 9},
                }
            },
        }
        issues, stats = _check_standard_completeness(data, "test.json")
        errors = [i for i in issues if i["level"] == "ERROR"]
        assert len(errors) == 0
        assert stats["coverage"]["一级标准"]["base_rate"] == 100.0

    def test_missing_base_pollutants(self):
        """缺少基础污染物应报 WARNING/ERROR"""
        data = {
            "standard_name": "测试标准",
            "standard_id": "TEST-001",
            "grade_limits": {
                "一级标准": {
                    "COD": {"value": 50, "unit": "mg/L"},
                }
            },
        }
        issues, stats = _check_standard_completeness(data, "test.json")
        assert len(issues) > 0
        assert stats["coverage"]["一级标准"]["base_rate"] < 100

    def test_empty_grade_limits(self):
        """空 grade_limits 应报 ERROR"""
        data = {
            "standard_name": "测试标准",
            "standard_id": "TEST-001",
            "grade_limits": {},
        }
        issues, stats = _check_standard_completeness(data, "test.json")
        errors = [i for i in issues if i["level"] == "ERROR"]
        assert len(errors) > 0

    def test_pollutant_dictionary_coverage(self):
        """污染物字典覆盖率检查"""
        result = validate_completeness()
        # 应该有输出
        assert "issues" in result
        assert "coverage_stats" in result


# =====================================================================
# 交叉比对
# =====================================================================

class TestCrossCheckValidator:
    """交叉比对测试"""

    def test_extract_numeric_limit_int(self):
        """int 限值提取"""
        assert _extract_numeric_limit(50) == 50.0

    def test_extract_numeric_limit_float(self):
        """float 限值提取"""
        assert _extract_numeric_limit(0.5) == 0.5

    def test_extract_numeric_limit_dict(self):
        """dict 限值提取"""
        assert _extract_numeric_limit({"value": 50, "unit": "mg/L"}) == 50.0

    def test_extract_numeric_limit_string(self):
        """string 限值提取"""
        assert _extract_numeric_limit("50") == 50.0

    def test_extract_numeric_limit_invalid(self):
        """无效限值返回 None"""
        assert _extract_numeric_limit("abc") is None
        assert _extract_numeric_limit({"min": 6, "max": 9}) is None

    def test_intra_standard_normal(self):
        """正常等级递增不应报 WARNING"""
        data = {
            "standard_name": "测试标准",
            "standard_id": "TEST-001",
            "grade_limits": {
                "一级标准": {"COD": {"value": 50}},
                "二级标准": {"COD": {"value": 100}},
                "三级标准": {"COD": {"value": 200}},
            },
        }
        issues = _check_intra_standard(data)
        warnings = [i for i in issues if i["level"] == "WARNING"]
        assert len(warnings) == 0

    def test_real_cross_check(self):
        """真实数据交叉比对应无 ERROR"""
        result = validate_cross_check()
        assert result["error_count"] == 0


# =====================================================================
# 集成测试：CLI validate
# =====================================================================

class TestValidateIntegration:
    """validate 命令集成测试"""

    def test_validate_returns_dict_with_all_sections(self):
        """validate 应返回包含三个校验维度的字典"""
        from validators.structure import validate_structure
        from validators.completeness import validate_completeness
        from validators.cross_check import validate_cross_check

        results = {
            "structure": validate_structure(),
            "completeness": validate_completeness(),
            "cross_check": validate_cross_check(),
        }

        for section in ("structure", "completeness", "cross_check"):
            assert section in results
            assert "error_count" in results[section]
            assert "warning_count" in results[section]
            assert "issues" in results[section]

    def test_validate_json_serializable(self):
        """校验结果应可序列化为 JSON"""
        from validators.structure import validate_structure
        result = validate_structure()
        json_str = json.dumps(result, ensure_ascii=False)
        assert len(json_str) > 0

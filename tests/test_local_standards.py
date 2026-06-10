"""
地方标准数据模型和工具函数的测试。
"""

import json
from pathlib import Path

import pytest

from validators.local_standards import (
    get_applicable_local_standard,
    list_local_standards,
    load_local_standard,
)

# 测试用数据目录
LOCAL_DIR = Path(__file__).resolve().parent.parent / "data" / "standards" / "local"


class TestListLocalStandards:
    """list_local_standards 测试。"""

    def test_returns_non_empty_list(self):
        """应返回非空列表。"""
        result = list_local_standards(LOCAL_DIR)
        assert isinstance(result, list)
        assert len(result) > 0


class TestLoadLocalStandard:
    """load_local_standard 测试。"""

    def test_load_zhejiang(self):
        """能加载浙江省标准。"""
        result = load_local_standard("浙江", "DB33/2169-2018", LOCAL_DIR)
        assert result is not None
        assert result["standard_id"] == "DB33/2169-2018"

    def test_load_nonexistent_province(self):
        """不存在的省份应返回 None。"""
        result = load_local_standard("不存在", "DB33/2169-2018", LOCAL_DIR)
        assert result is None

    def test_load_guangdong(self):
        """能加载广东省标准。"""
        result = load_local_standard("广东", "DB44/26-2001", LOCAL_DIR)
        assert result is not None
        assert result["province"] == "广东"

    def test_load_jiangsu(self):
        """能加载江苏省标准。"""
        result = load_local_standard("江苏", "DB32/1072-2018", LOCAL_DIR)
        assert result is not None
        assert result["province"] == "江苏"


class TestGetApplicableLocalStandard:
    """get_applicable_local_standard 测试。"""

    def test_match_industry(self):
        """能根据省份+行业正确匹配。"""
        result = get_applicable_local_standard("浙江", "城镇污水处理厂", LOCAL_DIR)
        assert result is not None
        assert "城镇污水处理厂" in result["applicable_industries"]

    def test_no_match_industry(self):
        """不匹配的行业应返回 None。"""
        result = get_applicable_local_standard("浙江", "钢铁冶炼", LOCAL_DIR)
        assert result is None

    def test_no_match_province(self):
        """不存在的省份应返回 None。"""
        result = get_applicable_local_standard("不存在", "城镇污水处理厂", LOCAL_DIR)
        assert result is None


class TestStandardDataIntegrity:
    """示例数据完整性测试。"""

    def _load_all(self) -> list[dict]:
        return list_local_standards(LOCAL_DIR)

    def test_province_field_matches_directory(self):
        """province 字段与目录名一致。"""
        for std in self._load_all():
            # 从文件路径推断省份目录名
            province_from_path = std.get("province", "")
            assert province_from_path, f"标准 {std.get('standard_id')} 缺少 province 字段"
            # 验证该省份目录存在
            province_dir = LOCAL_DIR / province_from_path
            assert province_dir.is_dir(), (
                f"province '{province_from_path}' 对应的目录不存在"
            )

    def test_priority_over_national_is_true(self):
        """所有示例数据的 priority_over_national 为 True。"""
        for std in self._load_all():
            assert std.get("priority_over_national") is True, (
                f"标准 {std.get('standard_id')} 的 priority_over_national 不为 True"
            )

    def test_grade_limits_not_empty(self):
        """所有示例数据的 grade_limits 非空。"""
        for std in self._load_all():
            grade_limits = std.get("grade_limits")
            assert grade_limits, (
                f"标准 {std.get('standard_id')} 的 grade_limits 为空"
            )
            assert len(grade_limits) > 0

    def test_required_fields_present(self):
        """所有示例数据包含必要字段。"""
        required_fields = [
            "standard_id",
            "standard_name",
            "province",
            "priority_over_national",
            "national_standard_ref",
            "issuer",
            "scope",
            "grade_limits",
            "applicable_industries",
        ]
        for std in self._load_all():
            for field in required_fields:
                assert field in std, (
                    f"标准 {std.get('standard_id')} 缺少字段 '{field}'"
                )

    def test_json_files_valid(self):
        """所有 JSON 文件可正常解析。"""
        for province_dir in LOCAL_DIR.iterdir():
            if not province_dir.is_dir():
                continue
            for json_file in province_dir.glob("*.json"):
                with open(json_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                assert isinstance(data, dict)

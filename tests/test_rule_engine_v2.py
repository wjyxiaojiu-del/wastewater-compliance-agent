"""规则引擎 v2 测试 — 3 层查找：许可证→地方标准→国家标准"""
import sys
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from backend.app.services.rule_engine import match_standard_v2


class TestMatchStandardV2:
    """match_standard_v2 3 层查找测试"""

    def test_national_fallback(self):
        """无许可证、无地方标准时，应 fallback 到国标"""
        with patch("validators.permit_manager.find_permit_by_enterprise", return_value=None), \
             patch("validators.local_standards.get_applicable_local_standard", return_value=None):
            std_id, grade, source = match_standard_v2(
                industry="化工",
                discharge_type="排入地表水III类水域",
                province="北京",
                enterprise_name="某化工厂",
            )
            assert source == "national"
            assert "GB" in std_id or std_id == "GB8978-1996"

    def test_local_overrides_national(self):
        """有地方标准时应优先使用地方标准"""
        mock_local = {
            "standard_id": "DB33/2169-2018",
            "standard_name": "浙江省城镇污水处理厂标准",
            "province": "浙江",
            "grade_limits": {
                "一级标准": {
                    "COD": {"value": 40, "unit": "mg/L"},
                }
            },
        }
        with patch("validators.permit_manager.find_permit_by_enterprise", return_value=None), \
             patch("validators.local_standards.get_applicable_local_standard", return_value=mock_local):
            std_id, grade, source = match_standard_v2(
                industry="城镇污水处理厂",
                discharge_type="排入地表水III类水域",
                province="浙江",
                enterprise_name="某污水厂",
            )
            assert source == "local"
            assert std_id == "DB33/2169-2018"

    def test_permit_overrides_all(self):
        """有排污许可证时应最高优先级"""
        mock_permit = {
            "permit_id": "PWX-001",
            "enterprise_name": "杭州某印染有限公司",
            "discharge_ports": [
                {
                    "port_id": "DW001",
                    "port_name": "总排放口",
                    "limits": {
                        "COD": {"value": 60, "unit": "mg/L"},
                    },
                }
            ],
        }
        with patch("validators.permit_manager.find_permit_by_enterprise", return_value=mock_permit):
            std_id, grade, source, limits = match_standard_v2(
                industry="纺织",
                discharge_type="排入地表水IV类水域",
                province="浙江",
                enterprise_name="杭州某印染有限公司",
            )
            assert source == "permit"
            assert "PWX" in std_id

    def test_permit_returns_limits(self):
        """许可证匹配时应返回许可证限值"""
        mock_permit = {
            "permit_id": "PWX-001",
            "enterprise_name": "某企业",
            "discharge_ports": [
                {
                    "port_id": "DW001",
                    "port_name": "总排放口",
                    "limits": {
                        "COD": {"value": 55, "unit": "mg/L"},
                        "BOD5": {"value": 12, "unit": "mg/L"},
                    },
                }
            ],
        }
        with patch("validators.permit_manager.find_permit_by_enterprise", return_value=mock_permit):
            std_id, grade, source, limits = match_standard_v2(
                industry="纺织",
                discharge_type="排入地表水IV类水域",
                province="浙江",
                enterprise_name="某企业",
            )
            assert source == "permit"
            assert "COD" in limits

    def test_no_province_uses_national(self):
        """不指定省份时应使用国标"""
        std_id, grade, source = match_standard_v2(
            industry="化工",
            discharge_type="排入地表水III类水域",
        )
        assert source == "national"

    def test_empty_province_uses_national(self):
        """空省份应使用国标"""
        std_id, grade, source = match_standard_v2(
            industry="化工",
            discharge_type="排入地表水III类水域",
            province="",
        )
        assert source == "national"


class TestMatchStandardV2Integration:
    """集成测试（使用真实数据）"""

    def test_real_local_standard_match(self):
        """浙江应匹配到地方标准（如果数据存在）"""
        try:
            from validators.local_standards import list_local_standards
            standards = list_local_standards()
            if not standards:
                pytest.skip("无地方标准数据")
        except ImportError:
            pytest.skip("local_standards 模块不可用")

        std_id, grade, source = match_standard_v2(
            industry="城镇污水处理厂",
            discharge_type="排入地表水III类水域",
            province="浙江",
            enterprise_name="某污水厂",
        )
        # 如果有浙江的地方标准，source 应该是 local
        if source == "local":
            assert "DB33" in std_id

    def test_backward_compatible(self):
        """v2 在无额外参数时应与 v1 行为一致"""
        from backend.app.services.rule_engine import match_standard
        v1_id, v1_grade = match_standard("化工", "排入地表水III类水域")
        v2_id, v2_grade, source = match_standard_v2("化工", "排入地表水III类水域")
        assert source == "national"
        assert v1_id == v2_id

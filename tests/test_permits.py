"""排污许可证数据管理测试。"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from validators.permit_manager import (
    find_permit_by_enterprise,
    get_permit_limits,
    list_permits,
    load_permit,
)

PERMITS_DIR = Path(__file__).resolve().parent.parent / "data" / "standards" / "permits"


class TestListPermits:
    def test_returns_three_permits(self):
        permits = list_permits(PERMITS_DIR)
        assert len(permits) == 3

    def test_returns_list_of_dicts(self):
        permits = list_permits(PERMITS_DIR)
        assert all(isinstance(p, dict) for p in permits)


class TestLoadPermit:
    def test_load_existing_permit(self):
        permit = load_permit("PWX-330100-0001", PERMITS_DIR)
        assert permit is not None
        assert permit["permit_id"] == "PWX-330100-0001"
        assert permit["enterprise_name"] == "杭州某印染有限公司"

    def test_load_nonexistent_permit(self):
        permit = load_permit("不存在的许可证", PERMITS_DIR)
        assert permit is None


class TestFindPermitByEnterprise:
    def test_fuzzy_match(self):
        permit = find_permit_by_enterprise("杭州某印染", PERMITS_DIR)
        assert permit is not None
        assert "杭州某印染" in permit["enterprise_name"]

    def test_not_found(self):
        permit = find_permit_by_enterprise("不存在的企业", PERMITS_DIR)
        assert permit is None


class TestGetPermitLimits:
    def test_returns_flat_dict(self):
        permit = load_permit("PWX-330100-0001", PERMITS_DIR)
        limits = get_permit_limits(permit)
        assert isinstance(limits, dict)
        assert "COD" in limits
        assert limits["COD"] == 60.0
        assert limits["BOD5"] == 15.0

    def test_specify_port_id(self):
        permit = load_permit("PWX-320100-0002", PERMITS_DIR)
        # 默认第一个排放口
        limits_default = get_permit_limits(permit)
        assert limits_default["COD"] == 300.0

        # 指定第二个排放口
        limits_port2 = get_permit_limits(permit, port_id="DW002")
        assert limits_port2["COD"] == 250.0

    def test_values_are_numeric(self):
        """示例数据的限值为数值类型。"""
        for permit in list_permits(PERMITS_DIR):
            limits = get_permit_limits(permit)
            for pollutant, val in limits.items():
                if isinstance(val, dict):
                    # pH 等区间型
                    assert isinstance(val["min"], (int, float))
                    assert isinstance(val["max"], (int, float))
                else:
                    assert isinstance(val, (int, float)), (
                        f"{permit['permit_id']} 的 {pollutant} 值不是数值类型: {type(val)}"
                    )

    def test_ph_is_range(self):
        permit = load_permit("PWX-330100-0001", PERMITS_DIR)
        limits = get_permit_limits(permit)
        assert limits["pH"] == {"min": 6.0, "max": 9.0}

    def test_empty_ports(self):
        limits = get_permit_limits({"discharge_ports": []})
        assert limits == {}

"""排污许可证数据管理模块。

提供许可证的加载、查询和限值提取功能。
许可证限值优先级高于通用标准。
"""
from __future__ import annotations

import json
from pathlib import Path


_DEFAULT_PERMITS_DIR = Path(__file__).resolve().parent.parent / "data" / "standards" / "permits"


def list_permits(permits_dir: Path | None = None) -> list[dict]:
    """列出所有许可证。

    Args:
        permits_dir: 许可证目录路径，默认 data/standards/permits/

    Returns:
        许可证字典列表
    """
    permits_dir = permits_dir or _DEFAULT_PERMITS_DIR
    permits: list[dict] = []
    for json_file in sorted(permits_dir.glob("*.json")):
        with open(json_file, encoding="utf-8") as f:
            permits.append(json.load(f))
    return permits


def load_permit(permit_id: str, permits_dir: Path | None = None) -> dict | None:
    """加载指定许可证。

    Args:
        permit_id: 许可证编号，如 "PWX-330100-0001"
        permits_dir: 许可证目录路径

    Returns:
        许可证字典，未找到返回 None
    """
    permits_dir = permits_dir or _DEFAULT_PERMITS_DIR
    permit_file = permits_dir / f"{permit_id}.json"
    if not permit_file.exists():
        return None
    with open(permit_file, encoding="utf-8") as f:
        return json.load(f)


def find_permit_by_enterprise(enterprise_name: str, permits_dir: Path | None = None) -> dict | None:
    """按企业名查找许可证（模糊匹配）。

    Args:
        enterprise_name: 企业名称或名称片段
        permits_dir: 许可证目录路径

    Returns:
        匹配到的第一个许可证字典，未找到返回 None
    """
    for permit in list_permits(permits_dir):
        if enterprise_name in permit.get("enterprise_name", ""):
            return permit
    return None


def get_permit_limits(permit: dict, port_id: str | None = None) -> dict:
    """获取许可证排放限值（扁平化数值）。

    对于 pH 等区间型指标，返回 {"min": ..., "max": ...}。
    对于普通指标，提取 value 字段的数值。

    Args:
        permit: 许可证字典
        port_id: 排放口编号，默认使用第一个排放口

    Returns:
        扁平化的限值字典，如 {"COD": 60.0, "BOD5": 15.0, ...}
    """
    ports = permit.get("discharge_ports", [])
    if not ports:
        return {}

    # 选择排放口
    target_port = ports[0]
    if port_id:
        for port in ports:
            if port.get("port_id") == port_id:
                target_port = port
                break

    limits_raw = target_port.get("limits", {})
    result: dict = {}
    for pollutant, spec in limits_raw.items():
        if isinstance(spec, dict):
            if "min" in spec and "max" in spec:
                # 区间型指标（如 pH）
                result[pollutant] = {"min": float(spec["min"]), "max": float(spec["max"])}
            elif "value" in spec:
                result[pollutant] = float(spec["value"])
            else:
                result[pollutant] = spec
        else:
            # 直接数值
            result[pollutant] = float(spec)
    return result

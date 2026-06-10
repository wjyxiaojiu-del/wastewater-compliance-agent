"""
地方标准加载与查询工具模块。

提供列出、加载和匹配地方排放标准的功能。
"""

import json
from pathlib import Path
from typing import Optional


def _default_local_dir() -> Path:
    """返回默认的地方标准数据目录。"""
    return Path(__file__).resolve().parent.parent / "data" / "standards" / "local"


def list_local_standards(local_dir: Optional[Path] = None) -> list[dict]:
    """
    列出所有地方标准。

    遍历 local_dir 下所有省份目录，加载每个 JSON 文件。

    Args:
        local_dir: 地方标准根目录，默认为 data/standards/local/

    Returns:
        所有地方标准的列表，每个元素为一个 dict。
    """
    if local_dir is None:
        local_dir = _default_local_dir()

    standards = []
    if not local_dir.exists():
        return standards

    for province_dir in sorted(local_dir.iterdir()):
        if not province_dir.is_dir():
            continue
        for json_file in sorted(province_dir.glob("*.json")):
            try:
                with open(json_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                standards.append(data)
            except (json.JSONDecodeError, OSError):
                continue

    return standards


def load_local_standard(
    province: str, standard_id: str, local_dir: Optional[Path] = None
) -> Optional[dict]:
    """
    加载指定省份和编号的地方标准。

    Args:
        province: 省份名称（目录名），如 "浙江"
        standard_id: 标准编号，如 "DB33/2169-2018"
        local_dir: 地方标准根目录，默认为 data/standards/local/

    Returns:
        标准数据 dict，未找到则返回 None。
    """
    if local_dir is None:
        local_dir = _default_local_dir()

    province_dir = local_dir / province
    if not province_dir.is_dir():
        return None

    # 将标准编号中的 "/" 替换为 "_" 以匹配文件名
    filename = standard_id.replace("/", "_") + ".json"
    json_file = province_dir / filename

    if not json_file.is_file():
        # 回退：遍历目录查找 standard_id 匹配的文件
        for f in province_dir.glob("*.json"):
            try:
                with open(f, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
                if data.get("standard_id") == standard_id:
                    return data
            except (json.JSONDecodeError, OSError):
                continue
        return None

    try:
        with open(json_file, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return None


def get_applicable_local_standard(
    province: str, industry: str, local_dir: Optional[Path] = None
) -> Optional[dict]:
    """
    根据省份和行业找到适用的地方标准。

    遍历该省份目录下所有标准，返回第一个 applicable_industries 包含 industry 的标准。

    Args:
        province: 省份名称
        industry: 行业名称，如 "城镇污水处理厂"
        local_dir: 地方标准根目录

    Returns:
        匹配的标准 dict，未找到则返回 None。
    """
    if local_dir is None:
        local_dir = _default_local_dir()

    province_dir = local_dir / province
    if not province_dir.is_dir():
        return None

    for json_file in sorted(province_dir.glob("*.json")):
        try:
            with open(json_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            if industry in data.get("applicable_industries", []):
                return data
        except (json.JSONDecodeError, OSError):
            continue

    return None

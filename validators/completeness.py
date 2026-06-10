"""完整性检查 — 检查标准是否覆盖基础污染物清单"""
from pathlib import Path
import json


# 基础污染物清单（综合标准和城镇污水厂应覆盖）
BASE_POLLUTANTS = [
    "COD", "BOD5", "SS", "NH3-N", "TP", "TN", "pH",
]

# 中英文污染物名映射（标准 JSON 中可能用中文名）
POLLUTANT_ALIASES = {
    "NH3-N": ["氨氮", "NH3-N", "NH3N"],
    "TP": ["总磷", "TP"],
    "TN": ["总氮", "TN"],
    "COD": ["COD", "化学需氧量"],
    "BOD5": ["BOD5", "BOD", "五日生化需氧量"],
    "SS": ["SS", "悬浮物"],
    "pH": ["pH", "pH值"],
}

# 推荐覆盖的扩展污染物
EXTENDED_POLLUTANTS = [
    "石油类", "动植物油", "色度", "总铬", "六价铬",
    "总镉", "总铅", "总汞", "总砷", "总镍",
    "氟化物", "硫化物", "挥发酚",
]

# 行业标准的预期污染物（这些标准只管控特定指标，缺少基础污染物是正常的）
# 格式: standard_id -> 该行业标准管控的核心污染物
INDUSTRY_EXPECTED_POLLUTANTS = {
    "GB13456-2012": ["COD", "SS", "石油类", "pH", "总锌", "总铬", "六价铬", "总镉", "总铅", "总汞", "总砷"],  # 钢铁
    "GB13458-2013": ["COD", "SS", "石油类", "pH", "氰化物", "挥发酚", "硫化物"],  # 合成氨
    "GB15580-2011": ["COD", "SS", "pH", "氟化物", "总磷", "总砷"],  # 磷肥
    "GB20426-2006": ["COD", "SS", "pH", "总铁", "总锰", "氟化物", "硫化物"],  # 煤炭
    "GB21900-2008": ["总铬", "六价铬", "总镍", "总镉", "总铅", "总汞", "总银", "总铜", "总锌"],  # 电镀
    "GB21902-2008": ["COD", "BOD5", "SS", "pH", "DMF"],  # 合成革
}

# 跳过检查的等级名称模式（车间排口只管控重金属，不适用常规指标检查）
SKIP_GRADE_PATTERNS = ["车间排口", "车间排放口"]


def validate_completeness(standards_dir: Path = None) -> dict:
    """检查所有标准的污染物覆盖率"""
    from backend.app.core.config import STANDARDS_DIR
    standards_dir = standards_dir or STANDARDS_DIR

    issues = []
    coverage_stats = []

    for std_file in sorted(standards_dir.glob("*.json")):
        if std_file.name == "pollutant_dictionary.json":
            continue
        try:
            with open(std_file, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, IOError):
            continue

        file_issues, stats = _check_standard_completeness(data, std_file.name)
        issues.extend(file_issues)
        coverage_stats.append(stats)

    # 检查污染物字典
    dict_issues = _check_pollutant_dictionary(standards_dir)
    issues.extend(dict_issues)

    error_count = sum(1 for i in issues if i["level"] == "ERROR")
    warning_count = sum(1 for i in issues if i["level"] == "WARNING")

    return {
        "error_count": error_count,
        "warning_count": warning_count,
        "issues": issues,
        "coverage_stats": coverage_stats,
    }


def _check_standard_completeness(data: dict, filename: str) -> tuple:
    """检查单个标准的完整性"""
    issues = []
    std_name = data.get("standard_name", filename)
    std_id = data.get("standard_id", "")
    grade_limits = data.get("grade_limits", {})

    if not grade_limits:
        issues.append({
            "level": "ERROR",
            "file": filename,
            "message": f"{std_name}: grade_limits 为空",
        })
        return issues, {"file": filename, "name": std_name, "grades": 0, "coverage": {}}

    # 判断是否为行业特定标准
    is_industry_specific = std_id in INDUSTRY_EXPECTED_POLLUTANTS
    expected_pollutants = INDUSTRY_EXPECTED_POLLUTANTS.get(std_id, BASE_POLLUTANTS)

    grade_coverage = {}
    for grade_name, pollutants in grade_limits.items():
        if not isinstance(pollutants, dict):
            continue

        # 跳过车间排口等特殊等级
        if any(pattern in grade_name for pattern in SKIP_GRADE_PATTERNS):
            grade_coverage[grade_name] = {
                "total": len(pollutants),
                "base_rate": 100.0,
                "missing_base": [],
                "missing_extended": [],
                "skipped": True,
            }
            continue

        pollutant_names = set(pollutants.keys())
        # 收集所有别名以便匹配
        all_names = set(pollutant_names)
        for name in pollutant_names:
            for canonical, aliases in POLLUTANT_ALIASES.items():
                if name in aliases:
                    all_names.add(canonical)
                    all_names.update(aliases)

        missing_base = [p for p in expected_pollutants
                        if p not in all_names and not any(
                            alias in all_names for alias in POLLUTANT_ALIASES.get(p, [p])
                        )]
        missing_extended = [p for p in EXTENDED_POLLUTANTS if p not in pollutant_names]

        base_rate = (len(expected_pollutants) - len(missing_base)) / len(expected_pollutants) * 100

        if missing_base:
            if is_industry_specific:
                # 行业标准缺少的污染物标记为 INFO（可能是正常的）
                issues.append({
                    "level": "INFO",
                    "file": filename,
                    "message": f"{std_name}/{grade_name}: 行业标准未管控 {missing_base}（可能为行业特性）",
                })
            else:
                issues.append({
                    "level": "WARNING" if base_rate >= 50 else "ERROR",
                    "file": filename,
                    "message": f"{std_name}/{grade_name}: 缺少基础污染物 {missing_base}",
                })

        grade_coverage[grade_name] = {
            "total": len(pollutant_names),
            "base_rate": round(base_rate, 1),
            "missing_base": missing_base,
            "missing_extended": missing_extended,
        }

    return issues, {
        "file": filename,
        "name": std_name,
        "grades": len(grade_limits),
        "coverage": grade_coverage,
    }


def _check_pollutant_dictionary(standards_dir: Path) -> list:
    """检查污染物字典是否覆盖所有标准中出现的污染物"""
    issues = []
    dict_path = standards_dir / "pollutant_dictionary.json"

    if not dict_path.exists():
        issues.append({
            "level": "ERROR",
            "file": "pollutant_dictionary.json",
            "message": "污染物字典文件不存在",
        })
        return issues

    with open(dict_path, "r", encoding="utf-8") as f:
        dictionary = json.load(f)

    # 收集所有标准中出现的污染物名称
    all_pollutants = set()
    for std_file in standards_dir.glob("*.json"):
        if std_file.name == "pollutant_dictionary.json":
            continue
        try:
            with open(std_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            for grade_pollutants in data.get("grade_limits", {}).values():
                if isinstance(grade_pollutants, dict):
                    all_pollutants.update(grade_pollutants.keys())
        except (json.JSONDecodeError, IOError):
            continue

    # 检查字典覆盖率
    dict_names = set(dictionary.keys())
    # 也收集别名
    dict_aliases = set()
    for info in dictionary.values():
        if isinstance(info, dict):
            for alias in info.get("aliases", []):
                dict_aliases.add(alias)

    missing = all_pollutants - dict_names - dict_aliases
    if missing:
        issues.append({
            "level": "WARNING",
            "file": "pollutant_dictionary.json",
            "message": f"污染物字典未覆盖以下污染物: {sorted(missing)}",
        })

    return issues

"""交叉比对 — 跨标准对比同类污染物限值合理性"""
from pathlib import Path
import json


def validate_cross_check(standards_dir: Path = None) -> dict:
    """跨标准交叉比对"""
    from backend.app.core.config import STANDARDS_DIR
    standards_dir = standards_dir or STANDARDS_DIR

    issues = []

    # 加载所有标准
    standards = {}
    for std_file in sorted(standards_dir.glob("*.json")):
        if std_file.name == "pollutant_dictionary.json":
            continue
        try:
            with open(std_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            standards[data.get("standard_id", std_file.stem)] = data
        except (json.JSONDecodeError, IOError):
            continue

    # 1. 同一标准内不同等级的限值应递增（宽松等级 ≥ 严格等级）
    for std_id, data in standards.items():
        intra_issues = _check_intra_standard(data)
        issues.extend(intra_issues)

    # 2. 行业标准限值不应宽于综合标准（同等级）
    general_std = standards.get("GB8978-1996")
    if general_std:
        for std_id, data in standards.items():
            if std_id == "GB8978-1996":
                continue
            cross_issues = _check_against_general(data, general_std)
            issues.extend(cross_issues)

    error_count = sum(1 for i in issues if i["level"] == "ERROR")
    warning_count = sum(1 for i in issues if i["level"] == "WARNING")

    return {
        "error_count": error_count,
        "warning_count": warning_count,
        "issues": issues,
        "standards_checked": len(standards),
    }


def _extract_numeric_limit(limit_info) -> float | None:
    """从限值信息中提取数值"""
    if isinstance(limit_info, (int, float)):
        return float(limit_info)
    if isinstance(limit_info, dict):
        if "value" in limit_info:
            return float(limit_info["value"])
        # pH 等范围值不参与数值比较
        return None
    if isinstance(limit_info, str):
        try:
            return float(limit_info)
        except ValueError:
            return None
    return None


def _check_intra_standard(data: dict) -> list:
    """检查同一标准内：宽松等级限值应 ≥ 严格等级限值"""
    issues = []
    std_name = data.get("standard_name", data.get("standard_id", ""))
    grade_limits = data.get("grade_limits", {})

    grades = list(grade_limits.keys())
    if len(grades) < 2:
        return issues

    # 对每对等级进行比较
    for i, grade_a in enumerate(grades):
        for grade_b in grades[i + 1:]:
            pollutants_a = grade_limits[grade_a]
            pollutants_b = grade_limits[grade_b]
            if not isinstance(pollutants_a, dict) or not isinstance(pollutants_b, dict):
                continue

            common = set(pollutants_a.keys()) & set(pollutants_b.keys())
            for pname in common:
                if pname == "pH":
                    continue  # pH 是范围值，单独处理
                val_a = _extract_numeric_limit(pollutants_a[pname])
                val_b = _extract_numeric_limit(pollutants_b[pname])
                if val_a is None or val_b is None:
                    continue

                # 不检查相等的情况
                if val_a == val_b:
                    continue

                # 检测异常：如果"更严格"的等级反而限值更宽松
                # 这里只标记可疑项，不做硬性判断（因为等级命名不统一）
                if abs(val_a - val_b) / max(val_a, val_b) > 0.5:
                    # 差异超过 50% 时标记
                    issues.append({
                        "level": "INFO",
                        "file": data.get("standard_id", ""),
                        "message": (
                            f"{std_name}: {pname} 在 {grade_a}={val_a} 与 "
                            f"{grade_b}={val_b} 差异较大，请确认等级顺序"
                        ),
                    })

    return issues


def _check_against_general(industry_data: dict, general_data: dict) -> list:
    """检查行业标准限值是否异常宽于综合标准"""
    issues = []
    industry_name = industry_data.get("standard_name", "")
    general_name = general_data.get("standard_name", "污水综合排放标准")

    # 取行业标准的第一个等级 vs 综合标准的第一个等级（近似同级别比较）
    industry_grades = industry_data.get("grade_limits", {})
    general_grades = general_data.get("grade_limits", {})

    if not industry_grades or not general_grades:
        return issues

    # 取最严格的等级比较
    industry_first = list(industry_grades.values())[0]
    general_first = list(general_grades.values())[0]

    if not isinstance(industry_first, dict) or not isinstance(general_first, dict):
        return issues

    common = set(industry_first.keys()) & set(general_first.keys())
    for pname in common:
        if pname == "pH":
            continue
        val_ind = _extract_numeric_limit(industry_first[pname])
        val_gen = _extract_numeric_limit(general_first[pname])
        if val_ind is None or val_gen is None:
            continue

        # 行业标准限值 > 综合标准限值的 2 倍，标记为可疑
        if val_ind > val_gen * 2:
            issues.append({
                "level": "WARNING",
                "file": industry_data.get("standard_id", ""),
                "message": (
                    f"{industry_name} 最严格等级 {pname}={val_ind} 显著宽于"
                    f"{general_name} 的 {val_gen}，请核查"
                ),
            })

    return issues

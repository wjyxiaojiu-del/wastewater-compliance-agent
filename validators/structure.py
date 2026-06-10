"""结构一致性校验 — 检查标准 JSON 字段完整性与类型"""
from pathlib import Path
import json


def validate_structure(standards_dir: Path = None) -> dict:
    """校验所有标准 JSON 的结构一致性"""
    from backend.app.core.config import STANDARDS_DIR
    standards_dir = standards_dir or STANDARDS_DIR

    issues = []

    for std_file in sorted(standards_dir.glob("*.json")):
        if std_file.name == "pollutant_dictionary.json":
            continue
        try:
            with open(std_file, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, IOError) as e:
            issues.append({
                "level": "ERROR",
                "file": std_file.name,
                "message": f"JSON 解析失败: {e}",
            })
            continue

        file_issues = _validate_single_standard(data, std_file.name)
        issues.extend(file_issues)

    error_count = sum(1 for i in issues if i["level"] == "ERROR")
    warning_count = sum(1 for i in issues if i["level"] == "WARNING")

    return {
        "error_count": error_count,
        "warning_count": warning_count,
        "issues": issues,
        "files_checked": len(list(standards_dir.glob("*.json"))),
    }


def _validate_single_standard(data: dict, filename: str) -> list:
    """校验单个标准 JSON 的结构"""
    issues = []

    # 必须字段
    required_fields = ["standard_id", "standard_name", "grade_limits"]
    for field in required_fields:
        if field not in data:
            issues.append({
                "level": "ERROR",
                "file": filename,
                "message": f"缺少必须字段: {field}",
            })

    # grade_limits 类型检查
    if "grade_limits" in data:
        if not isinstance(data["grade_limits"], dict):
            issues.append({
                "level": "ERROR",
                "file": filename,
                "message": "grade_limits 必须是 dict 类型",
            })
        else:
            for grade_name, pollutants in data["grade_limits"].items():
                if not isinstance(pollutants, dict):
                    issues.append({
                        "level": "ERROR",
                        "file": filename,
                        "message": f"grade_limits['{grade_name}'] 必须是 dict 类型",
                    })
                    continue
                for pname, limit in pollutants.items():
                    _check_limit_format(issues, filename, grade_name, pname, limit)

    # 可选字段类型检查
    optional_str_fields = [
        "standard_name_en", "issuer", "issue_date",
        "implement_date", "scope", "notes",
    ]
    for field in optional_str_fields:
        if field in data and not isinstance(data[field], str):
            issues.append({
                "level": "WARNING",
                "file": filename,
                "message": f"{field} 应为 str 类型，实际为 {type(data[field]).__name__}",
            })

    # applicable_industries 类型检查
    if "applicable_industries" in data:
        if not isinstance(data["applicable_industries"], list):
            issues.append({
                "level": "WARNING",
                "file": filename,
                "message": "applicable_industries 应为 list 类型",
            })

    return issues


def _check_limit_format(issues: list, filename: str, grade: str, pollutant: str, limit):
    """检查单个限值的格式"""
    if pollutant == "pH":
        # pH 应有 min/max 或 dict 格式
        if isinstance(limit, dict):
            if "min" not in limit and "max" not in limit and "value" not in limit:
                issues.append({
                    "level": "WARNING",
                    "file": filename,
                    "message": f"{grade}/{pollutant}: dict 格式缺少 min/max/value",
                })
        elif isinstance(limit, str):
            if "~" not in limit and "-" not in limit:
                issues.append({
                    "level": "WARNING",
                    "file": filename,
                    "message": f"{grade}/{pollutant}: 字符串格式应为 '6~9'",
                })
    else:
        # 常规污染物应有 value + unit
        if isinstance(limit, dict):
            if "value" not in limit:
                issues.append({
                    "level": "WARNING",
                    "file": filename,
                    "message": f"{grade}/{pollutant}: dict 格式缺少 value 字段",
                })
            elif not isinstance(limit["value"], (int, float)):
                issues.append({
                    "level": "ERROR",
                    "file": filename,
                    "message": f"{grade}/{pollutant}: value 应为数值类型",
                })
            if "unit" not in limit:
                issues.append({
                    "level": "INFO",
                    "file": filename,
                    "message": f"{grade}/{pollutant}: 缺少 unit 字段（默认 mg/L）",
                })
        elif isinstance(limit, (int, float)):
            pass  # 纯数值格式可接受
        elif isinstance(limit, str):
            try:
                float(limit)
            except ValueError:
                issues.append({
                    "level": "WARNING",
                    "file": filename,
                    "message": f"{grade}/{pollutant}: 字符串无法解析为数值: {limit}",
                })
        else:
            issues.append({
                "level": "ERROR",
                "file": filename,
                "message": f"{grade}/{pollutant}: 不支持的限值格式 {type(limit).__name__}",
            })

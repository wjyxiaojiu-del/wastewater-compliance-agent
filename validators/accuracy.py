"""数值准确性校验 — 对比本地标准 JSON 与抓取的官方数据"""
import json
from pathlib import Path
from typing import Optional


def validate_accuracy(
    standards_dir: Path = None,
    skip_fetch: bool = False,
    tolerance: float = 0.01,
) -> dict:
    """校验本地标准数据的数值准确性

    流程：
    1. 从官方来源抓取标准数据（可跳过）
    2. 逐个标准对比本地 vs 抓取的限值
    3. 输出差异报告

    Args:
        standards_dir: 本地标准目录，默认 data/standards/
        skip_fetch: 跳过网络抓取（仅做结构检查）
        tolerance: 数值容差（相对误差），默认 1%
    """
    from backend.app.core.config import STANDARDS_DIR
    standards_dir = standards_dir or STANDARDS_DIR

    issues = []
    checked_count = 0

    if skip_fetch:
        issues.append({
            "level": "INFO",
            "file": "-",
            "message": "跳过网络抓取，仅检查本地数据完整性",
        })
        # 本地数据完整性检查
        for std_file in sorted(standards_dir.glob("*.json")):
            if std_file.name == "pollutant_dictionary.json":
                continue
            file_issues = _check_local_data_integrity(std_file)
            issues.extend(file_issues)
            checked_count += 1
    else:
        # 真正的对比校验
        fetched = _fetch_all_standards()
        if not fetched:
            issues.append({
                "level": "WARNING",
                "file": "-",
                "message": "无法从官方来源获取标准数据，请检查网络或稍后重试",
            })
        else:
            for std_file in sorted(standards_dir.glob("*.json")):
                if std_file.name == "pollutant_dictionary.json":
                    continue
                try:
                    with open(std_file, "r", encoding="utf-8") as f:
                        local_data = json.load(f)
                except (json.JSONDecodeError, IOError):
                    continue

                std_id = local_data.get("standard_id", std_file.stem)
                if std_id in fetched:
                    diffs = compare_limits(
                        _extract_local_limits(local_data),
                        _extract_local_limits(fetched[std_id]),
                        tolerance=tolerance,
                    )
                    for d in diffs:
                        level = "ERROR" if d["type"] == "value_diff" else "WARNING"
                        issues.append({
                            "level": level,
                            "file": std_file.name,
                            "message": (
                                f"[{std_id}] {d['key']}: "
                                f"本地={d.get('local', '缺失')}, "
                                f"官方={d.get('fetched', '缺失')} "
                                f"({d['type']})"
                            ),
                        })
                    checked_count += 1

    error_count = sum(1 for i in issues if i["level"] == "ERROR")
    warning_count = sum(1 for i in issues if i["level"] == "WARNING")

    return {
        "error_count": error_count,
        "warning_count": warning_count,
        "issues": issues,
        "checked_count": checked_count,
    }


def _extract_local_limits(data: dict) -> dict[str, float]:
    """从标准 JSON 中提取所有数值限值

    返回: {"等级/污染物": 数值} 的扁平 dict
    """
    limits = {}
    for grade_name, pollutants in data.get("grade_limits", {}).items():
        if not isinstance(pollutants, dict):
            continue
        for pname, limit_info in pollutants.items():
            if pname == "pH":
                continue  # pH 是范围值，不参与数值对比
            val = _to_numeric(limit_info)
            if val is not None:
                limits[f"{grade_name}/{pname}"] = val
    return limits


def _to_numeric(limit_info) -> Optional[float]:
    """将限值信息转为数值"""
    if isinstance(limit_info, (int, float)):
        return float(limit_info)
    if isinstance(limit_info, dict):
        if "value" in limit_info:
            try:
                return float(limit_info["value"])
            except (ValueError, TypeError):
                return None
        return None
    if isinstance(limit_info, str):
        # 尝试提取开头的数值（处理 "10(15磷酸铵)" 这类格式）
        import re
        m = re.match(r'^([\d.]+)', limit_info.strip())
        if m:
            try:
                return float(m.group(1))
            except ValueError:
                return None
    return None


def compare_limits(
    local: dict[str, float],
    fetched: dict[str, float],
    tolerance: float = 0.01,
) -> list[dict]:
    """对比两组限值，返回差异列表

    Args:
        local: 本地限值 {"等级/污染物": 数值}
        fetched: 抓取的限值
        tolerance: 相对误差容差

    Returns:
        差异列表，每项包含 key, type, local, fetched
    """
    diffs = []
    all_keys = set(local.keys()) | set(fetched.keys())

    for key in sorted(all_keys):
        local_val = local.get(key)
        fetched_val = fetched.get(key)

        if local_val is None:
            diffs.append({
                "key": key,
                "type": "missing_local",
                "local": None,
                "fetched": fetched_val,
            })
        elif fetched_val is None:
            diffs.append({
                "key": key,
                "type": "missing_fetched",
                "local": local_val,
                "fetched": None,
            })
        else:
            # 数值对比（带容差）
            if fetched_val == 0:
                relative_diff = abs(local_val - fetched_val)
            else:
                relative_diff = abs(local_val - fetched_val) / abs(fetched_val)

            if relative_diff > tolerance:
                diffs.append({
                    "key": key,
                    "type": "value_diff",
                    "local": local_val,
                    "fetched": fetched_val,
                    "relative_diff": round(relative_diff, 4),
                })

    return diffs


def _fetch_all_standards() -> dict[str, dict]:
    """从官方来源抓取所有标准数据

    返回: {"standard_id": 标准数据dict} 或空 dict
    """
    try:
        from fetchers.web_scraper import fetch_standard_list, fetch_standard_detail
        from fetchers.llm_parser import parse_standard_from_html, validate_parsed_standard
    except ImportError:
        return {}

    result = {}
    sources = ["mee", "openstd"]

    for source in sources:
        try:
            standards = fetch_standard_list(source=source)
        except Exception:
            continue

        for item in standards:
            url = item.get("url")
            std_id = item.get("standard_id", "")
            if not url or not std_id:
                continue

            try:
                detail = fetch_standard_detail(url)
            except Exception:
                continue

            html = detail.get("content_html", "")
            if not html:
                continue

            try:
                parsed = parse_standard_from_html(html, standard_id_hint=std_id)
            except Exception:
                continue

            if parsed and not validate_parsed_standard(parsed):
                result[std_id] = parsed

    return result


def _check_local_data_integrity(std_file: Path) -> list:
    """检查本地标准数据的内部一致性"""
    issues = []
    try:
        with open(std_file, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, IOError) as e:
        issues.append({
            "level": "ERROR",
            "file": std_file.name,
            "message": f"文件读取失败: {e}",
        })
        return issues

    std_id = data.get("standard_id", std_file.stem)

    # 检查限值数值合理性
    for grade_name, pollutants in data.get("grade_limits", {}).items():
        if not isinstance(pollutants, dict):
            continue
        for pname, limit_info in pollutants.items():
            val = _to_numeric(limit_info)
            if val is not None:
                # 检查负数限值
                if val < 0:
                    issues.append({
                        "level": "ERROR",
                        "file": std_file.name,
                        "message": f"[{std_id}] {grade_name}/{pname}: 限值为负数 ({val})",
                    })
                # 检查异常大值（>10000 mg/L 通常不合理）
                if val > 10000:
                    issues.append({
                        "level": "WARNING",
                        "file": std_file.name,
                        "message": f"[{std_id}] {grade_name}/{pname}: 限值异常大 ({val})，请核查",
                    })

    return issues

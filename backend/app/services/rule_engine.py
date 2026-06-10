"""规则计算引擎 — 核心合规判断逻辑"""
import json
from pathlib import Path
from backend.app.models.data_models import (
    DiagnosisRequest, DiagnosisResult, PollutantResult,
    RiskLevel, OverallRisk
)
from backend.app.core.config import (
    STANDARDS_DIR, RISK_THRESHOLDS, DISCHARGE_TO_GRADE,
    INDUSTRY_STANDARD_MAP, GRADE_MATCH_RULES,
)

# 标准文件缓存（运行期间不变化，避免重复磁盘 IO）
_standard_cache: dict[str, dict] = {}
_pollutant_dict_cache: dict | None = None
_alias_reverse_index: dict[str, str] | None = None  # alias -> 标准名称


def _build_alias_index(dictionary: dict):
    """构建别名反向索引"""
    global _alias_reverse_index
    if _alias_reverse_index is not None:
        return
    idx = {}
    for std_name, info in dictionary.items():
        for alias in info.get("aliases", [std_name]):
            idx[alias] = std_name
    _alias_reverse_index = idx


def load_standard(standard_id: str) -> dict:
    """加载排放标准文件（带缓存）"""
    if standard_id in _standard_cache:
        return _standard_cache[standard_id]
    filename = standard_id.replace("-", "_") + ".json"
    path = STANDARDS_DIR / filename
    if not path.exists():
        raise FileNotFoundError(f"标准文件不存在: {path}")
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    _standard_cache[standard_id] = data
    return data


def load_pollutant_dictionary() -> dict:
    """加载污染物字典（带缓存）"""
    global _pollutant_dict_cache
    if _pollutant_dict_cache is not None:
        return _pollutant_dict_cache
    path = STANDARDS_DIR / "pollutant_dictionary.json"
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    _pollutant_dict_cache = data
    return data


def resolve_pollutant_name(name: str, dictionary: dict) -> str | None:
    """将别名解析为标准名称（O(1) 反向索引查找）"""
    _build_alias_index(dictionary)
    return _alias_reverse_index.get(name)


def get_pollutant_info(name: str, dictionary: dict) -> dict | None:
    """获取污染物详细信息"""
    if name in dictionary:
        return dictionary[name]
    resolved = resolve_pollutant_name(name, dictionary)
    if resolved:
        return dictionary[resolved]
    return None


def determine_risk_level(exceed_ratio: float) -> RiskLevel:
    """根据超标倍数判定风险等级"""
    if exceed_ratio <= 0:
        return RiskLevel.COMPLIANT
    elif exceed_ratio <= 0.2:
        return RiskLevel.WARNING
    elif exceed_ratio <= 1.0:
        return RiskLevel.MILD
    elif exceed_ratio <= 3.0:
        return RiskLevel.MODERATE
    else:
        return RiskLevel.SEVERE


def _parse_limit(limit_info, pollutant_name: str = "") -> tuple:
    """解析限值信息，兼容 dict / int / float / str 多种格式
    返回: (limit_value, unit, is_range, min_val, max_val)
    """
    # dict 格式
    if isinstance(limit_info, dict):
        unit = limit_info.get("unit", "mg/L")
        if "min" in limit_info or "max" in limit_info:
            min_val = limit_info.get("min", 0)
            max_val = limit_info.get("max", 999)
            return None, unit, True, min_val, max_val
        else:
            val = limit_info.get("value")
            return val, unit, False, None, None

    # str 格式 (如 "6~9" 或 "100")
    if isinstance(limit_info, str):
        if "~" in limit_info or "-" in limit_info and pollutant_name == "pH":
            parts = limit_info.replace("-", "~").split("~")
            try:
                min_val = float(parts[0])
                max_val = float(parts[1])
                return None, "-", True, min_val, max_val
            except (ValueError, IndexError):
                pass
        # 尝试解析数值
        try:
            return float(limit_info), "mg/L", False, None, None
        except ValueError:
            return None, "mg/L", False, None, None

    # int / float 格式
    if isinstance(limit_info, (int, float)):
        return float(limit_info), "mg/L", False, None, None

    return None, "mg/L", False, None, None


def check_pollutant(name: str, value: float, limits: dict, dictionary: dict) -> PollutantResult:
    """检查单个污染物是否达标"""
    # 解析污染物名称
    resolved_name = resolve_pollutant_name(name, dictionary) or name
    pollutant_info = get_pollutant_info(name, dictionary) or {}

    full_name = pollutant_info.get("full_name", name)

    # 查找限值（先尝试解析后的名称，再尝试原始名称）
    lookup_name = resolved_name if resolved_name in limits else name
    if lookup_name not in limits:
        # 最后尝试不区分大小写匹配
        for key in limits:
            if key.lower() == name.lower() or key.lower() == resolved_name.lower():
                lookup_name = key
                break

    if lookup_name not in limits:
        return PollutantResult(
            name=name,
            full_name=full_name,
            detected_value=value,
            unit="mg/L",
            standard_name="",
            standard_grade="",
            limit_value="无对应限值",
            exceed_ratio=0.0,
            risk_level=RiskLevel.COMPLIANT,
            explanation=f"当前标准中未找到 {name} 的限值规定，无法进行合规判断。",
            treatment_suggestions=[]
        )

    limit_info = limits[lookup_name]
    limit_value, unit, is_range, min_val, max_val = _parse_limit(limit_info, resolved_name)

    # pH 特殊处理（范围值）
    if resolved_name == "pH" or is_range:
        if min_val is None or max_val is None:
            min_val, max_val = 6, 9
        limit_str = f"{min_val}~{max_val}"

        if min_val <= value <= max_val:
            # 在范围内，计算接近边界的程度
            dist_to_edge = min(value - min_val, max_val - value)
            margin = (max_val - min_val) / 2
            if margin > 0:
                proximity = 1 - (dist_to_edge / margin)
                exceed_ratio = max(0, proximity - 0.7) / 0.3 * 0.2
            else:
                exceed_ratio = 0
        else:
            # 超出范围
            if value < min_val:
                exceed_ratio = (min_val - value) / (max_val - min_val)
            else:
                exceed_ratio = (value - max_val) / (max_val - min_val)

        risk = determine_risk_level(exceed_ratio)

        if risk == RiskLevel.COMPLIANT:
            explanation = f"pH 检测值 {value}，在允许范围 {limit_str} 内，判定为达标。"
        elif risk == RiskLevel.WARNING:
            explanation = f"pH 检测值 {value}，虽在允许范围 {limit_str} 内，但接近边界值，存在风险。"
        else:
            direction = "低于下限" if value < min_val else "高于上限"
            explanation = f"pH 检测值 {value}，{direction}，超出允许范围 {limit_str}，判定为超标。"

        return PollutantResult(
            name=name,
            full_name=full_name,
            detected_value=value,
            unit=unit,
            standard_name="",
            standard_grade="",
            limit_value=limit_str,
            exceed_ratio=round(exceed_ratio, 3),
            risk_level=risk,
            explanation=explanation,
            treatment_suggestions=pollutant_info.get("treatment_suggestions", [])
        )

    # 常规数值限值
    if limit_value is None:
        limit_str = "无明确限值"
        exceed_ratio = 0.0
        risk = RiskLevel.COMPLIANT
        explanation = f"{full_name} 检测值为 {value}{unit}，标准中无明确限值。"
    else:
        limit_str = f"{limit_value}{unit}"
        if value <= limit_value:
            # 达标，计算接近程度
            if limit_value > 0:
                proximity = value / limit_value
                if proximity >= 0.8:
                    exceed_ratio = (proximity - 0.8) / 0.2 * 0.2
                else:
                    exceed_ratio = 0.0
            else:
                exceed_ratio = 0.0
        else:
            # 超标
            exceed_ratio = (value - limit_value) / limit_value

        risk = determine_risk_level(exceed_ratio)

        if risk == RiskLevel.COMPLIANT:
            explanation = f"{full_name} 检测值 {value}{unit}，低于限值 {limit_str}，判定为达标。"
        elif risk == RiskLevel.WARNING:
            explanation = f"{full_name} 检测值 {value}{unit}，虽未超过限值 {limit_str}，但已十分接近，建议关注。"
        elif risk == RiskLevel.MILD:
            explanation = f"{full_name} 检测值 {value}{unit}，超过限值 {limit_str}，超标 {exceed_ratio:.1%}，判定为轻度超标。"
        elif risk == RiskLevel.MODERATE:
            explanation = f"{full_name} 检测值 {value}{unit}，超过限值 {limit_str}，超标 {exceed_ratio:.1%}，判定为中度超标，需尽快整改。"
        else:
            explanation = f"{full_name} 检测值 {value}{unit}，严重超过限值 {limit_str}，超标 {exceed_ratio:.1%}，判定为严重超标，须立即停止排放并整改。"

    return PollutantResult(
        name=name,
        full_name=full_name,
        detected_value=value,
        unit=unit,
        standard_name="",
        standard_grade="",
        limit_value=limit_str,
        exceed_ratio=round(exceed_ratio, 3),
        risk_level=risk,
        explanation=explanation,
        treatment_suggestions=pollutant_info.get("treatment_suggestions", [])
    )


def match_standard(industry: str, discharge_type: str) -> tuple[str, str]:
    """匹配排放标准和等级，返回 (standard_id, grade)

    采用数据驱动的规则表匹配，替代硬编码 if/elif 链。
    匹配流程：
      1. 行业 → 标准 ID（INDUSTRY_STANDARD_MAP）
      2. 规则表按优先级匹配（GRADE_MATCH_RULES）
      3. 智能模糊匹配兜底
    """
    # 第一步：确定适用的标准
    standard_id = INDUSTRY_STANDARD_MAP.get(industry, "GB8978-1996")

    # 第二步：加载标准，获取可用 grade 列表
    try:
        std_data = load_standard(standard_id)
        available_grades = list(std_data.get("grade_limits", {}).keys())
    except Exception:
        available_grades = []

    if not available_grades:
        # 标准文件加载失败，使用兜底映射
        grade = DISCHARGE_TO_GRADE.get(discharge_type, "二级标准")
        return standard_id, grade

    # 第三步：按规则表匹配
    for rule_std, keywords, grade_name in GRADE_MATCH_RULES:
        # 标准 ID 筛选（None 表示匹配所有标准）
        if rule_std is not None and rule_std != standard_id:
            continue
        # 排放去向关键词匹配（空列表表示无条件匹配）
        if keywords and not all(kw in discharge_type for kw in keywords):
            continue
        # 检查推荐的 grade 是否在该标准中存在
        if grade_name in available_grades:
            return standard_id, grade_name

    # 第四步：智能模糊匹配兜底
    grade = _fuzzy_match_grade(discharge_type, available_grades)
    return standard_id, grade


def _fuzzy_match_grade(discharge_type: str, available_grades: list[str]) -> str:
    """根据排放去向语义，从可用 grade 列表中模糊匹配最佳选项"""
    is_direct = "地表水" in discharge_type
    is_indirect = "下水道" in discharge_type or "污水处理厂" in discharge_type

    # 直接排放：优先匹配含"直接"的 grade
    if is_direct:
        for g in available_grades:
            if "直接排放" in g and "特别" not in g:
                return g
        for g in available_grades:
            if "直接" in g:
                return g

    # 间接排放：优先匹配含"间接"的 grade
    if is_indirect:
        for g in available_grades:
            if "间接排放" in g and "特别" not in g:
                return g
        for g in available_grades:
            if "间接" in g or "预处理" in g:
                return g

    # 最终兜底：返回第一个 grade
    return available_grades[0]


def determine_overall_risk(results: list[PollutantResult]) -> tuple[OverallRisk, str]:
    """基于所有单项结果判定综合风险等级"""
    if not results:
        return OverallRisk.LOW, "无检测数据，无法判断。"

    severity_scores = {
        RiskLevel.COMPLIANT: 0,
        RiskLevel.WARNING: 1,
        RiskLevel.MILD: 3,
        RiskLevel.MODERATE: 6,
        RiskLevel.SEVERE: 10,
    }

    total_score = sum(severity_scores.get(r.risk_level, 0) for r in results)
    exceed_count = sum(1 for r in results if r.risk_level not in (RiskLevel.COMPLIANT, RiskLevel.WARNING))
    severe_count = sum(1 for r in results if r.risk_level == RiskLevel.SEVERE)
    moderate_count = sum(1 for r in results if r.risk_level == RiskLevel.MODERATE)

    # 判定逻辑
    if severe_count > 0 or total_score >= 15:
        risk = OverallRisk.CRITICAL
        summary = f"检测 {len(results)} 项指标中，{exceed_count} 项超标（含 {severe_count} 项严重超标），综合判定为极高风险，须立即采取整改措施。"
    elif moderate_count > 0 or total_score >= 8:
        risk = OverallRisk.HIGH
        summary = f"检测 {len(results)} 项指标中，{exceed_count} 项超标，综合判定为高风险，建议尽快整改。"
    elif exceed_count > 0 or total_score >= 3:
        risk = OverallRisk.MEDIUM
        summary = f"检测 {len(results)} 项指标中，{exceed_count} 项超标，综合判定为中等风险，建议关注并改进处理工艺。"
    elif total_score > 0:
        risk = OverallRisk.LOW
        summary = f"检测 {len(results)} 项指标基本达标，存在个别指标接近限值，建议持续关注。"
    else:
        risk = OverallRisk.LOW
        summary = f"检测 {len(results)} 项指标全部达标，水质状况良好。"

    return risk, summary


def run_diagnosis(request: DiagnosisRequest) -> DiagnosisResult:
    """执行完整的合规诊断"""
    # 1. 匹配标准
    standard_id, grade = match_standard(request.industry, request.discharge_type)
    standard_data = load_standard(standard_id)
    dictionary = load_pollutant_dictionary()

    standard_name = standard_data["standard_name"]
    limits = standard_data["grade_limits"].get(grade, {})

    # 2. 逐项检查
    results = []
    for p in request.pollutants:
        result = check_pollutant(p.name, p.value, limits, dictionary)
        result.standard_name = standard_name
        result.standard_grade = grade
        results.append(result)

    # 3. 综合判定
    overall_risk, summary = determine_overall_risk(results)

    # 4. 统计
    compliance_count = sum(1 for r in results if r.risk_level == RiskLevel.COMPLIANT)
    exceed_count = sum(1 for r in results if r.risk_level in (RiskLevel.MILD, RiskLevel.MODERATE, RiskLevel.SEVERE))
    warning_count = sum(1 for r in results if r.risk_level == RiskLevel.WARNING)

    return DiagnosisResult(
        enterprise_name=request.enterprise_name,
        industry=request.industry,
        province=request.province,
        city=request.city,
        discharge_port=request.discharge_port,
        discharge_type=request.discharge_type,
        detection_date=request.detection_date,
        standard_name=standard_name,
        standard_grade=grade,
        overall_risk=overall_risk,
        summary=summary,
        pollutant_results=results,
        compliance_count=compliance_count,
        exceed_count=exceed_count,
        warning_count=warning_count,
    )


def match_standard_v2(
    industry: str,
    discharge_type: str,
    province: str = "",
    enterprise_name: str = "",
    port_id: str = None,
) -> tuple[str, str, str] | tuple[str, str, str, dict]:
    """v2 版标准匹配 — 3 层查找：排污许可证 → 地方标准 → 国家标准

    返回: (standard_id, grade, source, limits?)
        source: "permit" | "local" | "national"
        limits: 当 source=="permit" 时返回许可证限值 dict
    """
    # 第一层：排污许可证（最高优先级）
    if enterprise_name:
        try:
            from validators.permit_manager import find_permit_by_enterprise, get_permit_limits
            permit = find_permit_by_enterprise(enterprise_name)
            if permit:
                limits = get_permit_limits(permit, port_id=port_id)
                if limits:
                    return permit["permit_id"], "排污许可证限值", "permit", limits
        except ImportError:
            pass

    # 第二层：地方标准
    if province:
        try:
            from validators.local_standards import get_applicable_local_standard
            local_std = get_applicable_local_standard(province, industry)
            if local_std:
                # 从地方标准中选最合适的 grade
                available_grades = list(local_std.get("grade_limits", {}).keys())
                grade = _select_grade_for_discharge(discharge_type, available_grades)
                return local_std["standard_id"], grade, "local"
        except ImportError:
            pass

    # 第三层：国家标准（兜底）
    standard_id, grade = match_standard(industry, discharge_type)
    return standard_id, grade, "national"


def _select_grade_for_discharge(discharge_type: str, available_grades: list[str]) -> str:
    """根据排放去向从可用等级中选择最合适的"""
    if not available_grades:
        return "一级标准"

    # 复用已有的模糊匹配逻辑
    return _fuzzy_match_grade(discharge_type, available_grades)

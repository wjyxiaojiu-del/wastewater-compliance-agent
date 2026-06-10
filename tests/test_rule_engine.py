"""规则引擎单元测试"""
import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from backend.app.services.rule_engine import (
    load_standard, load_pollutant_dictionary, resolve_pollutant_name,
    get_pollutant_info, determine_risk_level, _parse_limit,
    match_standard, check_pollutant, run_diagnosis, _fuzzy_match_grade,
    determine_overall_risk,
)
from backend.app.models.data_models import (
    DiagnosisRequest, PollutantInput, RiskLevel, OverallRisk,
)


# =====================================================================
# load_standard / load_pollutant_dictionary
# =====================================================================

class TestLoadStandard:
    def test_load_valid_standard(self):
        data = load_standard("GB8978-1996")
        assert data["standard_id"] == "GB8978-1996"
        assert "grade_limits" in data
        assert "一级标准" in data["grade_limits"]

    def test_load_industry_standard(self):
        data = load_standard("GB18918-2002")
        assert data["standard_id"] == "GB18918-2002"
        assert "一级A标准" in data["grade_limits"]

    def test_load_nonexistent_raises(self):
        with pytest.raises(FileNotFoundError):
            load_standard("FAKE-STANDARD")

    def test_caching(self):
        d1 = load_standard("GB8978-1996")
        d2 = load_standard("GB8978-1996")
        assert d1 is d2  # 同一个对象（缓存命中）


class TestPollutantDictionary:
    def test_load(self):
        d = load_pollutant_dictionary()
        assert "COD" in d
        assert "aliases" in d["COD"]

    def test_resolve_alias(self):
        d = load_pollutant_dictionary()
        assert resolve_pollutant_name("COD", d) == "COD"
        assert resolve_pollutant_name("化学需氧量", d) == "COD"
        # NH3-N 可能是 "氨氮" 的别名
        nh3n = resolve_pollutant_name("NH3-N", d)
        assert nh3n is not None
        assert resolve_pollutant_name("FAKE", d) is None

    def test_get_info(self):
        d = load_pollutant_dictionary()
        info = get_pollutant_info("COD", d)
        assert info is not None
        assert "treatment_suggestions" in info

    def test_get_info_by_alias(self):
        d = load_pollutant_dictionary()
        info = get_pollutant_info("化学需氧量", d)
        assert info is not None


# =====================================================================
# determine_risk_level
# =====================================================================

class TestRiskLevel:
    def test_compliant(self):
        assert determine_risk_level(0.0) == RiskLevel.COMPLIANT
        assert determine_risk_level(-0.1) == RiskLevel.COMPLIANT

    def test_warning(self):
        assert determine_risk_level(0.1) == RiskLevel.WARNING
        assert determine_risk_level(0.2) == RiskLevel.WARNING

    def test_mild(self):
        assert determine_risk_level(0.3) == RiskLevel.MILD
        assert determine_risk_level(1.0) == RiskLevel.MILD

    def test_moderate(self):
        assert determine_risk_level(1.5) == RiskLevel.MODERATE
        assert determine_risk_level(3.0) == RiskLevel.MODERATE

    def test_severe(self):
        assert determine_risk_level(3.1) == RiskLevel.SEVERE
        assert determine_risk_level(10.0) == RiskLevel.SEVERE


# =====================================================================
# _parse_limit
# =====================================================================

class TestParseLimit:
    def test_dict_with_value(self):
        val, unit, is_range, mn, mx = _parse_limit({"value": 100, "unit": "mg/L"})
        assert val == 100
        assert unit == "mg/L"
        assert is_range is False

    def test_dict_with_range(self):
        val, unit, is_range, mn, mx = _parse_limit({"min": 6, "max": 9})
        assert val is None
        assert is_range is True
        assert mn == 6
        assert mx == 9

    def test_int(self):
        val, unit, is_range, mn, mx = _parse_limit(100)
        assert val == 100.0
        assert unit == "mg/L"

    def test_float(self):
        val, unit, is_range, mn, mx = _parse_limit(0.5)
        assert val == 0.5

    def test_string_number(self):
        val, unit, is_range, mn, mx = _parse_limit("100")
        assert val == 100.0

    def test_string_range(self):
        val, unit, is_range, mn, mx = _parse_limit("6~9", "pH")
        assert is_range is True
        assert mn == 6.0
        assert mx == 9.0


# =====================================================================
# match_standard
# =====================================================================

class TestMatchStandard:
    def test_chemical_indirect(self):
        sid, grade = match_standard("化工", "排入城镇下水道")
        assert sid == "GB8978-1996"
        assert grade == "三级标准"

    def test_chemical_direct(self):
        sid, grade = match_standard("化工", "排入地表水III类水域")
        assert sid == "GB8978-1996"
        assert grade == "一级标准"

    def test_wwtp_direct(self):
        sid, grade = match_standard("城镇污水处理厂", "排入地表水III类水域")
        assert sid == "GB18918-2002"
        assert grade == "一级B标准"

    def test_wwtp_indirect(self):
        sid, grade = match_standard("城镇污水处理厂", "排入城镇污水处理厂")
        assert sid == "GB18918-2002"
        assert grade == "三级标准"

    def test_steel_direct(self):
        sid, grade = match_standard("钢铁", "排入地表水III类水域")
        assert sid == "GB13456-2012"
        assert grade == "钢铁联合企业直接排放"

    def test_steel_indirect(self):
        sid, grade = match_standard("钢铁", "排入城镇下水道")
        assert sid == "GB13456-2012"
        assert grade == "间接排放"

    def test_beer_direct(self):
        sid, grade = match_standard("啤酒", "排入地表水III类水域")
        assert sid == "GB19821-2005"
        assert grade == "排放标准（排入自然水体）"

    def test_beer_indirect(self):
        sid, grade = match_standard("啤酒", "排入城镇下水道")
        assert sid == "GB19821-2005"
        assert grade == "预处理标准（排入城镇下水道）"

    def test_textile_direct(self):
        sid, grade = match_standard("纺织", "排入地表水III类水域")
        assert sid == "GB4287-2012"
        assert grade == "直接排放"

    def test_textile_indirect(self):
        sid, grade = match_standard("纺织", "排入城镇污水处理厂")
        assert sid == "GB4287-2012"
        assert grade == "间接排放"

    def test_meat_direct(self):
        sid, grade = match_standard("肉类加工", "排入地表水III类水域")
        assert "13457" in sid
        assert grade == "一级标准"

    def test_meat_indirect(self):
        sid, grade = match_standard("肉类加工", "排入城镇下水道")
        assert "13457" in sid
        assert grade == "三级标准"

    def test_coal(self):
        sid, grade = match_standard("煤炭", "排入地表水III类水域")
        assert sid == "GB20426-2006"
        assert grade == "采煤废水（新建）"

    def test_electroplate(self):
        sid, grade = match_standard("电镀", "排入城镇下水道")
        assert sid == "GB21900-2008"
        assert grade == "新建企业总排放口"

    def test_unknown_industry_fallback(self):
        sid, grade = match_standard("未知行业", "排入城镇下水道")
        assert sid == "GB8978-1996"
        assert grade == "三级标准"

    def test_fuzzy_match_direct(self):
        """测试模糊匹配：available_grades 中没有精确匹配时的兜底"""
        grades = ["制浆企业直接排放", "造纸企业直接排放", "联合生产企业直接排放"]
        result = _fuzzy_match_grade("排入地表水III类水域", grades)
        assert "直接排放" in result

    def test_fuzzy_match_indirect(self):
        grades = ["直接排放", "间接排放"]
        result = _fuzzy_match_grade("排入城镇污水处理厂", grades)
        assert result == "间接排放"


# =====================================================================
# check_pollutant
# =====================================================================

class TestCheckPollutant:
    @pytest.fixture
    def limits(self):
        std = load_standard("GB8978-1996")
        return std["grade_limits"]["三级标准"]

    @pytest.fixture
    def dictionary(self):
        return load_pollutant_dictionary()

    def test_compliant(self, limits, dictionary):
        r = check_pollutant("COD", 300, limits, dictionary)
        assert r.risk_level == RiskLevel.COMPLIANT
        assert r.exceed_ratio == 0.0

    def test_exceed(self, limits, dictionary):
        r = check_pollutant("COD", 600, limits, dictionary)
        assert r.risk_level in (RiskLevel.WARNING, RiskLevel.MODERATE, RiskLevel.SEVERE)
        assert r.exceed_ratio > 0

    def test_ph_in_range(self, limits, dictionary):
        r = check_pollutant("pH", 7.0, limits, dictionary)
        assert r.risk_level == RiskLevel.COMPLIANT

    def test_ph_out_of_range(self, limits, dictionary):
        r = check_pollutant("pH", 4.0, limits, dictionary)
        assert r.risk_level != RiskLevel.COMPLIANT

    def test_alias_resolved(self, limits, dictionary):
        r = check_pollutant("化学需氧量", 300, limits, dictionary)
        assert r.name == "化学需氧量"

    def test_no_limit_found(self, limits, dictionary):
        r = check_pollutant("不存在的指标", 100, limits, dictionary)
        assert "无对应限值" in str(r.limit_value)


# =====================================================================
# determine_overall_risk
# =====================================================================

class TestOverallRisk:
    def test_all_compliant(self):
        from backend.app.models.data_models import PollutantResult
        results = [
            PollutantResult(name="COD", full_name="化学需氧量", detected_value=50,
                           unit="mg/L", standard_name="", standard_grade="",
                           limit_value="500", exceed_ratio=0, risk_level=RiskLevel.COMPLIANT,
                           explanation="", treatment_suggestions=[])
        ]
        risk, summary = determine_overall_risk(results)
        assert risk == OverallRisk.LOW

    def test_severe_exceed(self):
        from backend.app.models.data_models import PollutantResult
        results = [
            PollutantResult(name="COD", full_name="化学需氧量", detected_value=2000,
                           unit="mg/L", standard_name="", standard_grade="",
                           limit_value="500", exceed_ratio=3.0, risk_level=RiskLevel.SEVERE,
                           explanation="", treatment_suggestions=[])
        ]
        risk, summary = determine_overall_risk(results)
        assert risk == OverallRisk.CRITICAL

    def test_empty(self):
        risk, summary = determine_overall_risk([])
        assert risk == OverallRisk.LOW


# =====================================================================
# run_diagnosis (端到端)
# =====================================================================

class TestRunDiagnosis:
    def test_basic(self):
        req = DiagnosisRequest(
            enterprise_name="Test", industry="化工", province="江苏",
            discharge_port="DW001", discharge_type="排入城镇下水道",
            pollutants=[PollutantInput(name="COD", value=500, unit="mg/L")],
        )
        r = run_diagnosis(req)
        assert "污水" in r.standard_name
        assert r.standard_grade == "三级标准"
        assert len(r.pollutant_results) == 1
        # COD=500 限值=500，刚好在边界（接近度 100% → 临界风险）
        assert r.pollutant_results[0].risk_level in (RiskLevel.COMPLIANT, RiskLevel.WARNING)

    def test_exceed(self):
        req = DiagnosisRequest(
            enterprise_name="Test", industry="化工", province="江苏",
            discharge_port="DW001", discharge_type="排入城镇下水道",
            pollutants=[
                PollutantInput(name="COD", value=1000, unit="mg/L"),
                PollutantInput(name="NH3-N", value=50, unit="mg/L"),
            ],
        )
        r = run_diagnosis(req)
        assert r.exceed_count > 0

    def test_wwtp(self):
        req = DiagnosisRequest(
            enterprise_name="TestWWTP", industry="城镇污水处理厂", province="湖北",
            discharge_port="DW001", discharge_type="排入地表水III类水域",
            pollutants=[
                PollutantInput(name="COD", value=50, unit="mg/L"),
                PollutantInput(name="NH3-N", value=8, unit="mg/L"),
            ],
        )
        r = run_diagnosis(req)
        assert "18918" in r.standard_name or "城镇" in r.standard_name
        assert r.standard_grade == "一级B标准"

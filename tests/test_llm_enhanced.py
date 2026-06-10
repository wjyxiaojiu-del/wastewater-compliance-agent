"""LLM 增强功能测试 — 法规引用 + 分级整改方案"""
import sys
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from backend.app.models.data_models import (
    DiagnosisResult, PollutantResult, RiskLevel, OverallRisk,
)


def _make_result(overall_risk=OverallRisk.LOW, pollutant_risks=None):
    """辅助：构造测试用 DiagnosisResult"""
    if pollutant_risks is None:
        pollutant_risks = [RiskLevel.COMPLIANT]
    pollutants = []
    for i, risk in enumerate(pollutant_risks):
        pollutants.append(PollutantResult(
            name=f"P{i}",
            full_name=f"污染物{i}",
            detected_value=50.0,
            unit="mg/L",
            standard_name="测试标准",
            standard_grade="一级标准",
            limit_value="100mg/L",
            exceed_ratio=0.0 if risk == RiskLevel.COMPLIANT else 0.5,
            risk_level=risk,
            explanation="测试",
            treatment_suggestions=[],
        ))
    return DiagnosisResult(
        enterprise_name="测试企业",
        industry="化工",
        province="浙江",
        city="杭州",
        discharge_port="总排放口",
        discharge_type="排入地表水III类水域",
        detection_date="2024-01-01",
        standard_name="测试标准",
        standard_grade="一级标准",
        overall_risk=overall_risk,
        summary="测试摘要",
        pollutant_results=pollutants,
        compliance_count=sum(1 for p in pollutants if p.risk_level == RiskLevel.COMPLIANT),
        exceed_count=sum(1 for p in pollutants if p.risk_level in (RiskLevel.MILD, RiskLevel.MODERATE, RiskLevel.SEVERE)),
        warning_count=0,
    )


class TestGenerateExplanationEnhanced:
    """法规引用增强测试"""

    def test_prompt_includes_clause_reference_instruction(self):
        """Prompt 应要求引用标准条款编号"""
        from backend.app.services.llm_service import generate_explanation
        result = _make_result()

        with patch("backend.app.services.llm_service._call_llm") as mock_llm:
            mock_llm.return_value = "测试回复"
            generate_explanation(result, rag_context="参考条款")

            # 检查 system prompt 包含条款引用要求
            call_args = mock_llm.call_args
            system_prompt = call_args[0][0]
            assert "条款" in system_prompt or "引用" in system_prompt or "条" in system_prompt

    def test_prompt_includes_standard_name(self):
        """Prompt 应包含标准名称"""
        from backend.app.services.llm_service import generate_explanation
        result = _make_result()

        with patch("backend.app.services.llm_service._call_llm") as mock_llm:
            mock_llm.return_value = "测试回复"
            generate_explanation(result, rag_context="")

            call_args = mock_llm.call_args
            user_prompt = call_args[0][1]
            assert "测试标准" in user_prompt


class TestGenerateRemediationPlan:
    """分级整改方案测试"""

    def test_mild_exceed_gets_adjustment_plan(self):
        """轻度超标应给出运行参数调整建议"""
        from backend.app.services.llm_service import generate_remediation_plan
        result = _make_result(
            overall_risk=OverallRisk.MEDIUM,
            pollutant_risks=[RiskLevel.COMPLIANT, RiskLevel.MILD],
        )

        with patch("backend.app.services.llm_service._call_llm") as mock_llm:
            mock_llm.return_value = "调整曝气量，优化污泥回流比"
            plan = generate_remediation_plan(result)

            assert plan is not None
            assert len(plan) > 0
            # 检查 prompt 包含轻度调整相关词
            call_args = mock_llm.call_args
            user_prompt = call_args[0][1]
            assert "轻度" in user_prompt or "调整" in user_prompt

    def test_moderate_exceed_gets_upgrade_plan(self):
        """中度超标应给出工艺改造建议"""
        from backend.app.services.llm_service import generate_remediation_plan
        result = _make_result(
            overall_risk=OverallRisk.HIGH,
            pollutant_risks=[RiskLevel.MODERATE, RiskLevel.MILD],
        )

        with patch("backend.app.services.llm_service._call_llm") as mock_llm:
            mock_llm.return_value = "增加深度处理单元"
            plan = generate_remediation_plan(result)

            assert plan is not None
            call_args = mock_llm.call_args
            user_prompt = call_args[0][1]
            assert "中度" in user_prompt or "改造" in user_prompt

    def test_severe_exceed_gets_emergency_plan(self):
        """严重超标应给出紧急措施"""
        from backend.app.services.llm_service import generate_remediation_plan
        result = _make_result(
            overall_risk=OverallRisk.CRITICAL,
            pollutant_risks=[RiskLevel.SEVERE, RiskLevel.MODERATE],
        )

        with patch("backend.app.services.llm_service._call_llm") as mock_llm:
            mock_llm.return_value = "立即停止排放，启动应急预案"
            plan = generate_remediation_plan(result)

            assert plan is not None
            call_args = mock_llm.call_args
            user_prompt = call_args[0][1]
            assert "严重" in user_prompt or "紧急" in user_prompt or "立即" in user_prompt

    def test_no_exceed_returns_none(self):
        """全部达标时应返回 None"""
        from backend.app.services.llm_service import generate_remediation_plan
        result = _make_result(
            overall_risk=OverallRisk.LOW,
            pollutant_risks=[RiskLevel.COMPLIANT, RiskLevel.COMPLIANT],
        )
        plan = generate_remediation_plan(result)
        assert plan is None

    def test_plan_includes_cost_estimate(self):
        """整改方案应包含投资估算相关提示"""
        from backend.app.services.llm_service import generate_remediation_plan
        result = _make_result(
            overall_risk=OverallRisk.HIGH,
            pollutant_risks=[RiskLevel.MODERATE],
        )

        with patch("backend.app.services.llm_service._call_llm") as mock_llm:
            mock_llm.return_value = "改造方案含投资估算"
            generate_remediation_plan(result)

            call_args = mock_llm.call_args
            system_prompt = call_args[0][0]
            # 应要求包含投资/成本/周期信息
            assert any(kw in system_prompt for kw in ["投资", "成本", "周期", "费用", "预算"])


class TestDiagnosisServiceIntegration:
    """诊断服务集成测试"""

    def test_enhanced_diagnosis_calls_remediation(self):
        """增强诊断应调用整改方案生成"""
        from backend.app.services.diagnosis_service import run_enhanced_diagnosis
        from backend.app.models.data_models import DiagnosisRequest, PollutantInput

        request = DiagnosisRequest(
            enterprise_name="测试企业",
            industry="化工",
            province="浙江",
            city="杭州",
            discharge_port="总排放口",
            discharge_type="排入地表水III类水域",
            detection_date="2024-01-01",
            pollutants=[
                PollutantInput(name="COD", value=200.0),
            ],
        )

        with patch("backend.app.services.llm_service.is_llm_available", return_value=True), \
             patch("backend.app.services.llm_service.generate_explanation", return_value="解释"), \
             patch("backend.app.services.llm_service.generate_pollutant_explanation", return_value="详情"), \
             patch("backend.app.services.llm_service.generate_remediation_plan", return_value="整改方案"):
            result = run_enhanced_diagnosis(request)
            # 结果应包含整改方案
            assert hasattr(result, 'remediation_plan')

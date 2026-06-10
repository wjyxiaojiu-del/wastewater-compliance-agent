"""增强诊断服务 — 串联规则引擎 + RAG + LLM"""
from backend.app.models.data_models import DiagnosisRequest, DiagnosisResult
from backend.app.services.rule_engine import run_diagnosis, match_standard_v2, load_standard, load_pollutant_dictionary, check_pollutant, determine_overall_risk
from backend.app.services.report_generator import generate_report
from backend.app.services import rag_service
from backend.app.services import llm_service


def run_enhanced_diagnosis(request: DiagnosisRequest) -> DiagnosisResult:
    """执行增强版合规诊断（规则引擎 + RAG + LLM + 3层标准查找）"""
    # 第一步：3 层标准匹配（许可证 → 地方标准 → 国家标准）
    v2_result = match_standard_v2(
        industry=request.industry,
        discharge_type=request.discharge_type,
        province=request.province or "",
        enterprise_name=request.enterprise_name or "",
    )

    if len(v2_result) == 4:
        # 许可证匹配，直接使用许可证限值
        standard_id, grade, source, permit_limits = v2_result
        standard_name = f"{standard_id}（排污许可证）"
        limits = permit_limits
    else:
        standard_id, grade, source = v2_result
        standard_data = load_standard(standard_id)
        standard_name = standard_data["standard_name"]
        limits = standard_data["grade_limits"].get(grade, {})

    # 第二步：规则引擎精确判断（使用 v2 匹配到的标准和限值）
    if source == "permit":
        # 许可证限值直接构造结果
        dictionary = load_pollutant_dictionary()
        results = []
        for p in request.pollutants:
            result_item = check_pollutant(p.name, p.value, limits, dictionary)
            result_item.standard_name = standard_name
            result_item.standard_grade = grade
            results.append(result_item)
        overall_risk, summary = determine_overall_risk(results)
        compliance_count = sum(1 for r in results if r.risk_level.value == "达标")
        exceed_count = sum(1 for r in results if r.risk_level.value in ("轻度超标", "中度超标", "严重超标"))
        warning_count = sum(1 for r in results if r.risk_level.value == "临界风险")
        result = DiagnosisResult(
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
    else:
        result = run_diagnosis(request)

    # 记录标准来源信息
    source_labels = {
        "permit": "排污许可证",
        "local": "地方标准",
        "national": "国家标准",
    }
    result.standard_source = source
    result.standard_source_detail = source_labels.get(source, source)

    # 第二步：RAG 检索相关标准条款（多源检索）
    rag_context_parts = []

    # 2.1 为超标指标检索相关标准
    for p in result.pollutant_results:
        if p.risk_level.value not in ("达标",):
            try:
                docs = rag_service.retrieve_for_pollutant(
                    p.name,
                    standard_id=result.standard_name.split("（")[0] if "（" in result.standard_name else None,
                    grade=result.standard_grade,
                )
                for doc in docs[:2]:
                    rag_context_parts.append(doc["text"])
            except Exception:
                pass

    # 2.2 检索通用知识库中的行业相关文档
    try:
        industry_query = f"{request.industry} 废水处理 排放标准 工艺"
        docs = rag_service.retrieve_general(industry_query, n_results=3)
        for doc in docs[:2]:
            rag_context_parts.append(doc["text"])
    except Exception:
        pass

    # 2.3 检索治理建议
    exceed_pollutants = [p for p in result.pollutant_results
                         if p.risk_level.value not in ("达标",)]
    if exceed_pollutants:
        for p in exceed_pollutants[:3]:
            try:
                docs = rag_service.retrieve_for_treatment(p.name)
                for doc in docs[:1]:
                    rag_context_parts.append(doc["text"])
            except Exception:
                pass

    rag_context = "\n\n".join(rag_context_parts) if rag_context_parts else ""

    # 第三步：LLM 生成智能解释
    if llm_service.is_llm_available():
        # 生成整体诊断解释（含法规引用）
        ai_explanation = llm_service.generate_explanation(result, rag_context)
        if ai_explanation:
            result.summary = ai_explanation

        # 为超标指标生成详细解释
        for i, p in enumerate(result.pollutant_results):
            if p.risk_level.value not in ("达标",):
                pollutant_rag = ""
                try:
                    docs = rag_service.retrieve_for_treatment(p.name)
                    if docs:
                        pollutant_rag = docs[0]["text"]
                except Exception:
                    pass

                ai_detail = llm_service.generate_pollutant_explanation(
                    p, result.industry, pollutant_rag
                )
                if ai_detail:
                    result.pollutant_results[i].explanation = ai_detail

        # 生成分级整改方案
        remediation = llm_service.generate_remediation_plan(result, rag_context)
        if remediation:
            result.remediation_plan = remediation

    # 第四步：生成报告
    result.report_markdown = generate_report(result)

    return result

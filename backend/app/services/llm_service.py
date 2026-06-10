"""大模型服务 — 调用 LLM 生成智能解释和整改建议"""
import os
import time
from openai import OpenAI
from backend.app.models.data_models import (
    DiagnosisResult, PollutantResult, RiskLevel, OverallRisk
)

# 配置（通过环境变量设置）
LLM_API_KEY = os.environ.get("LLM_API_KEY", os.environ.get("OPENAI_API_KEY", ""))
LLM_BASE_URL = os.environ.get("LLM_BASE_URL", os.environ.get("OPENAI_BASE_URL", "https://api.deepseek.com"))
LLM_MODEL = os.environ.get("LLM_MODEL", "deepseek-chat")

_client = None


def _get_client() -> OpenAI | None:
    global _client
    if _client is not None:
        return _client
    if not LLM_API_KEY:
        return None
    _client = OpenAI(
        api_key=LLM_API_KEY,
        base_url=LLM_BASE_URL,
        timeout=30.0,  # 30秒超时
    )
    return _client


def _call_llm(system_prompt: str, user_prompt: str, temperature: float = 0.3, retries: int = 2) -> str | None:
    """调用 LLM，带重试机制，失败返回 None"""
    client = _get_client()
    if client is None:
        return None

    for attempt in range(retries + 1):
        try:
            response = client.chat.completions.create(
                model=LLM_MODEL,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=temperature,
                max_tokens=2000,
            )
            return response.choices[0].message.content
        except Exception as e:
            if attempt < retries:
                time.sleep(1.0 * (attempt + 1))  # 递增等待
                continue
            print(f"[LLM 调用失败] 已重试 {retries} 次: {e}")
            return None


def is_llm_available() -> bool:
    """检查 LLM 是否可用（尝试一次轻量调用）"""
    if not LLM_API_KEY:
        return False
    client = _get_client()
    if client is None:
        return False
    return True


def generate_explanation(
    result: DiagnosisResult,
    rag_context: str = "",
) -> str:
    """生成整体合规诊断的智能解释"""
    system_prompt = """你是一位资深的环保合规专家，擅长解读工业废水排放标准、分析检测数据、给出专业的合规诊断和整改建议。

你的回答要求：
1. 语言专业、准确、简洁
2. 必须引用具体的标准条款编号，例如"根据《GB18918-2002》第4.1.2条..."或"依据《水污染防治法》第XX条..."
3. 对超标指标给出明确的超标倍数和风险等级
4. 分析可能的超标原因（工艺、设备、管理等维度）
5. 给出具体可操作的整改建议，按优先级排序
6. 用中文回答
7. 如有 RAG 参考信息，优先引用其中的标准条款和限值"""

    # 组装检测数据
    pollutant_lines = []
    for p in result.pollutant_results:
        status = p.risk_level.value
        if p.exceed_ratio > 0:
            pollutant_lines.append(
                f"- {p.full_name}：检测值 {p.detected_value}{p.unit}，限值 {p.limit_value}，{status}（超标 {p.exceed_ratio:.1%}）"
            )
        else:
            pollutant_lines.append(
                f"- {p.full_name}：检测值 {p.detected_value}{p.unit}，限值 {p.limit_value}，{status}"
            )

    user_prompt = f"""请对以下企业的废水排放情况进行专业合规诊断分析：

【企业信息】
- 企业名称：{result.enterprise_name}
- 行业：{result.industry}
- 地区：{result.province} {result.city or ''}
- 排放口：{result.discharge_port}
- 排放去向：{result.discharge_type}

【执行标准】{result.standard_name}（{result.standard_grade}）

【检测数据与合规判定】
{chr(10).join(pollutant_lines)}

【综合风险等级】{result.overall_risk.value}

{f"【相关标准条款参考】{chr(10)}{rag_context}" if rag_context else ""}

请输出以下内容：
1. 总体合规评价（2-3句话）
2. 重点超标指标分析（逐项分析超标原因）
3. 整改建议（按优先级排序，给出具体措施）
4. 风险提示（需要注意的事项）"""

    response = _call_llm(system_prompt, user_prompt)
    return response


def generate_pollutant_explanation(
    pollutant_result: PollutantResult,
    enterprise_industry: str,
    rag_context: str = "",
) -> str:
    """为单项污染物生成详细解释"""
    if pollutant_result.risk_level == RiskLevel.COMPLIANT:
        return pollutant_result.explanation

    system_prompt = """你是一位工业废水治理专家。请针对具体超标指标给出专业的分析和建议。
回答要求简洁专业，用中文，200字以内。"""

    user_prompt = f"""企业行业：{enterprise_industry}
污染物：{pollutant_result.full_name}
检测值：{pollutant_result.detected_value}{pollutant_result.unit}
限值：{pollutant_result.limit_value}
超标倍数：{pollutant_result.exceed_ratio:.2f}
风险等级：{pollutant_result.risk_level.value}

{f"参考信息：{rag_context}" if rag_context else ""}

请简要分析超标原因并给出针对性的治理建议。"""

    response = _call_llm(system_prompt, user_prompt, temperature=0.4)
    return response or pollutant_result.explanation


def generate_compliance_summary(result: DiagnosisResult, rag_context: str = "") -> str:
    """生成一句话综合评价"""
    system_prompt = "你是环保合规专家。用一句简洁专业的话总结废水排放合规状况。中文，50字以内。"

    exceed_items = [p.full_name for p in result.pollutant_results
                    if p.risk_level not in (RiskLevel.COMPLIANT, RiskLevel.WARNING)]

    user_prompt = f"""企业：{result.enterprise_name}（{result.industry}）
标准：{result.standard_name}（{result.standard_grade}）
检测{len(result.pollutant_results)}项：达标{result.compliance_count}项，超标{result.exceed_count}项
超标指标：{', '.join(exceed_items) if exceed_items else '无'}
综合风险：{result.overall_risk.value}
请给出一句话综合评价。"""

    response = _call_llm(system_prompt, user_prompt, temperature=0.2)
    return response or result.summary


def generate_remediation_plan(result: DiagnosisResult, rag_context: str = "") -> str | None:
    """根据超标严重程度生成分级整改方案

    轻度超标 → 运行参数调整建议
    中度超标 → 工艺改造建议
    严重超标 → 紧急措施 + 长期方案

    全部达标时返回 None。
    """
    # 提取超标指标
    exceed_pollutants = [
        p for p in result.pollutant_results
        if p.risk_level not in (RiskLevel.COMPLIANT, RiskLevel.WARNING)
    ]
    if not exceed_pollutants:
        return None

    # 判断最高严重程度
    max_severity = max(
        exceed_pollutants,
        key=lambda p: {"轻度超标": 1, "中度超标": 2, "严重超标": 3}.get(p.risk_level.value, 0),
    )
    severity = max_severity.risk_level.value

    system_prompt = """你是一位工业废水治理工程专家。请根据超标严重程度给出分级整改方案。

回答要求：
1. 用中文，语言专业、简洁
2. 整改方案必须包含以下维度：
   - 紧急措施（如需要）
   - 短期调整（运行参数优化）
   - 中期改造（工艺升级）
   - 长期规划（管理体系建设）
3. 每个措施说明：预期效果、大致投资范围、实施周期
4. 按优先级排序，最紧急的排在前面
5. 引用相关法规条款作为整改依据"""

    # 组装超标指标信息
    exceed_lines = []
    for p in exceed_pollutants:
        exceed_lines.append(
            f"- {p.full_name}：检测值 {p.detected_value}{p.unit}，"
            f"限值 {p.limit_value}，{p.risk_level.value}（超标 {p.exceed_ratio:.1%}）"
        )

    user_prompt = f"""企业：{result.enterprise_name}（{result.industry}）
地区：{result.province} {result.city or ''}
执行标准：{result.standard_name}（{result.standard_grade}）
综合风险：{result.overall_risk.value}

超标指标：
{chr(10).join(exceed_lines)}

最高严重程度：{severity}

{f"参考信息：{rag_context}" if rag_context else ""}

请根据 "{severity}" 级别给出针对性的分级整改方案，包含紧急措施、短期调整、中期改造、长期规划四个维度，每个维度说明预期效果、投资范围和实施周期。"""

    response = _call_llm(system_prompt, user_prompt, temperature=0.3)
    return response

"""报告生成服务 — Markdown 格式的合规诊断报告"""
from datetime import datetime
from backend.app.models.data_models import DiagnosisResult, RiskLevel


def generate_report(result: DiagnosisResult) -> str:
    """生成 Markdown 格式的合规诊断报告"""
    now = datetime.now().strftime("%Y年%m月%d日 %H:%M")
    detection_date = result.detection_date or "未指定"

    # 风险等级图标
    risk_icons = {
        "低风险": "低",
        "中等风险": "中",
        "高风险": "高",
        "极高风险": "极高",
    }

    lines = []
    lines.append(f"# 废水排放合规诊断报告")
    lines.append("")
    lines.append(f"**报告生成时间**：{now}")
    lines.append("")
    lines.append("---")
    lines.append("")

    # 一、企业信息
    lines.append("## 一、企业基本信息")
    lines.append("")
    lines.append(f"| 项目 | 信息 |")
    lines.append(f"|---|---|")
    lines.append(f"| 企业名称 | {result.enterprise_name} |")
    lines.append(f"| 所属行业 | {result.industry} |")
    lines.append(f"| 所在地区 | {result.province} {result.city or ''} |")
    lines.append(f"| 排放口编号 | {result.discharge_port} |")
    lines.append(f"| 排放去向 | {result.discharge_type} |")
    lines.append(f"| 检测日期 | {detection_date} |")
    lines.append("")

    # 二、执行标准
    lines.append("## 二、执行标准")
    lines.append("")
    lines.append(f"- **标准名称**：{result.standard_name}")
    lines.append(f"- **执行等级**：{result.standard_grade}")
    lines.append("")

    # 三、综合诊断结论
    lines.append("## 三、综合诊断结论")
    lines.append("")
    lines.append(f"**综合风险等级：{risk_icons.get(result.overall_risk.value, '')} — {result.overall_risk.value}**")
    lines.append("")
    lines.append(f"> {result.summary}")
    lines.append("")

    # 统计概览
    total = len(result.pollutant_results)
    lines.append(f"共检测 **{total}** 项指标：**{result.compliance_count}** 项达标、"
                 f"**{result.warning_count}** 项临界风险、**{result.exceed_count}** 项超标。")
    lines.append("")

    # 四、逐项诊断明细
    lines.append("## 四、逐项诊断明细")
    lines.append("")
    lines.append("| 污染物 | 检测值 | 限值 | 超标倍数 | 判定 |")
    lines.append("|---|---|---|---|---|")

    for r in result.pollutant_results:
        if r.risk_level == RiskLevel.COMPLIANT:
            status = "达标"
        elif r.risk_level == RiskLevel.WARNING:
            status = "临界"
        elif r.risk_level == RiskLevel.MILD:
            status = f"超标{r.exceed_ratio:.0%}"
        elif r.risk_level == RiskLevel.MODERATE:
            status = f"超标{r.exceed_ratio:.0%}"
        else:
            status = f"超标{r.exceed_ratio:.0%}"

        lines.append(f"| {r.full_name} | {r.detected_value}{r.unit} | {r.limit_value} | "
                     f"{r.exceed_ratio:.2f} | {status} |")
    lines.append("")

    # 五、详细分析
    lines.append("## 五、详细分析")
    lines.append("")

    for i, r in enumerate(result.pollutant_results, 1):
        lines.append(f"### {i}. {r.full_name}")
        lines.append("")
        lines.append(f"{r.explanation}")
        lines.append("")

    # 六、整改建议
    has_exceed = any(r.risk_level not in (RiskLevel.COMPLIANT, RiskLevel.WARNING)
                     for r in result.pollutant_results)

    if has_exceed:
        lines.append("## 六、整改建议")
        lines.append("")

        for r in result.pollutant_results:
            if r.risk_level not in (RiskLevel.COMPLIANT, RiskLevel.WARNING) and r.treatment_suggestions:
                lines.append(f"### {r.full_name}")
                lines.append("")
                for j, suggestion in enumerate(r.treatment_suggestions, 1):
                    lines.append(f"{j}. {suggestion}")
                lines.append("")

    # 七、分级整改方案（如有）
    if result.remediation_plan:
        lines.append("## 七、分级整改方案")
        lines.append("")
        lines.append(result.remediation_plan)
        lines.append("")

    # 八、风险提示
    lines.append(f"## {'八' if result.remediation_plan else '七'}、风险提示")
    lines.append("")
    lines.append("1. 本报告基于企业提供的检测数据和现行排放标准进行自动诊断，仅供合规参考。")
    lines.append("2. 实际合规判定应以当地生态环境主管部门的要求为准。")
    lines.append("3. 部分地区或行业可能有更严格的地方标准或行业标准，请注意核实。")
    lines.append("4. 建议定期开展自行监测，及时掌握排放状况。")
    lines.append("")
    lines.append("---")
    lines.append(f"*报告由「排放智查」系统自动生成 — {now}*")

    return "\n".join(lines)

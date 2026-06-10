"""批量导入页面 — Excel/CSV 导入检测数据并批量诊断"""
import json
import streamlit as st
from pathlib import Path
from backend.app.models.data_models import DiagnosisRequest, PollutantInput
from backend.app.services.diagnosis_service import run_enhanced_diagnosis
from backend.app.services.rule_engine import run_diagnosis
from backend.app.services.report_generator import generate_report
from backend.app.services import history_service
from frontend.components.shared import display_result

IMPORT_EXAMPLE_DIR = Path(__file__).parent.parent.parent / "data" / "templates"


def _generate_template_csv() -> bytes:
    """生成 CSV 模板"""
    import io, csv
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "企业名称", "行业", "省份", "城市", "排放口编号",
        "排放去向", "检测日期",
        "COD", "BOD5", "SS", "NH3-N", "TP", "TN",
        "pH", "石油类", "色度",
    ])
    writer.writerow([
        "示例化工有限公司", "化工", "江苏", "南京", "DW001",
        "排入地表水III类水域", "2024-01-15",
        85, 25, 40, 12, 1.5, 25,
        7.2, 3.0, 30,
    ])
    return buf.getvalue().encode("utf-8-sig")


def _generate_long_template_csv() -> bytes:
    """生成长表格式 CSV 模板"""
    import io, csv
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "企业名称", "行业", "省份", "城市", "排放口编号",
        "排放去向", "检测日期", "污染物", "检测值", "单位",
    ])
    data = [
        ["示例化工有限公司", "化工", "江苏", "南京", "DW001", "排入地表水III类水域", "2024-01-15", "COD", 85, "mg/L"],
        ["示例化工有限公司", "化工", "江苏", "南京", "DW001", "排入地表水III类水域", "2024-01-15", "BOD5", 25, "mg/L"],
        ["示例化工有限公司", "化工", "江苏", "南京", "DW001", "排入地表水III类水域", "2024-01-15", "SS", 40, "mg/L"],
        ["示例化工有限公司", "化工", "江苏", "南京", "DW001", "排入地表水III类水域", "2024-01-15", "NH3-N", 12, "mg/L"],
        ["示例化工有限公司", "化工", "江苏", "南京", "DW001", "排入地表水III类水域", "2024-01-15", "TP", 1.5, "mg/L"],
        ["示例纺织有限公司", "纺织", "浙江", "杭州", "DW001", "排入城镇污水处理厂", "2024-01-15", "COD", 200, "mg/L"],
        ["示例纺织有限公司", "纺织", "浙江", "杭州", "DW001", "排入城镇污水处理厂", "2024-01-15", "色度", 80, "倍"],
    ]
    for row in data:
        writer.writerow(row)
    return buf.getvalue().encode("utf-8-sig")


def _convert_to_requests(parsed_data: list[dict]) -> list[DiagnosisRequest]:
    """将解析后的 dict 列表转为 DiagnosisRequest"""
    requests = []
    for d in parsed_data:
        pollutants = []
        for p in d.get("pollutants", []):
            if p.get("value", 0) > 0:
                pollutants.append(PollutantInput(
                    name=p["name"], value=float(p["value"]), unit=p.get("unit", "mg/L")
                ))
        if not pollutants:
            continue
        requests.append(DiagnosisRequest(
            enterprise_name=d.get("enterprise_name", "未命名企业"),
            industry=d.get("industry", "其他工业"),
            province=d.get("province", "北京"),
            city=d.get("city"),
            discharge_port=d.get("discharge_port", "DW001"),
            discharge_type=d.get("discharge_type", "排入地表水III类水域"),
            detection_date=d.get("detection_date"),
            pollutants=pollutants,
        ))
    return requests


def render():
    st.markdown("""
    <div class="hero-banner fade-in-up">
        <h1 style="margin:0; font-size:1.8rem;">批量导入检测数据</h1>
        <p style="margin:0.4rem 0 0 0; opacity:0.85; font-size:0.95rem;">
            支持 Excel (.xlsx) 和 CSV 文件，自动识别宽表/长表格式
        </p>
    </div>
    """, unsafe_allow_html=True)

    tab_upload, tab_template = st.tabs(["上传文件", "下载模板"])

    with tab_template:
        st.markdown("""
        <div class="upload-drop-zone">
            <div style="font-size:2.5rem; margin-bottom:0.5rem;">📋</div>
            <div style="font-size:1.05rem; font-weight:600; color:var(--wa-text); margin-bottom:0.3rem;">
                下载导入模板
            </div>
            <p style="font-size:0.88rem; color:var(--wa-text-secondary); margin:0;">
                选择适合您数据格式的模板，填入检测数据后上传
            </p>
        </div>
        """, unsafe_allow_html=True)
        st.markdown("""
        支持两种数据格式：

        **格式A — 宽表**：每行一个企业，污染物作为列名
        ```
        企业名称 | 行业 | 省份 | COD | BOD5 | SS | NH3-N
        XX公司  | 化工 | 江苏 | 85  | 25   | 40 | 12
        ```

        **格式B — 长表**：每行一条污染物记录
        ```
        企业名称 | 行业 | 污染物 | 检测值 | 单位
        XX公司  | 化工 | COD    | 85    | mg/L
        XX公司  | 化工 | BOD5   | 25    | mg/L
        ```
        """)

        col1, col2 = st.columns(2)
        with col1:
            st.download_button(
                "下载宽表模板 (CSV)",
                data=_generate_template_csv(),
                file_name="排放数据模板_宽表.csv",
                mime="text/csv",
                use_container_width=True,
            )
        with col2:
            st.download_button(
                "下载长表模板 (CSV)",
                data=_generate_long_template_csv(),
                file_name="排放数据模板_长表.csv",
                mime="text/csv",
                use_container_width=True,
            )

    with tab_upload:
        st.markdown("""
        <div class="upload-drop-zone">
            <div style="font-size:2.5rem; margin-bottom:0.5rem;">📄</div>
            <div style="font-size:1.05rem; font-weight:600; color:var(--wa-text); margin-bottom:0.3rem;">
                上传检测数据文件
            </div>
            <p style="font-size:0.88rem; color:var(--wa-text-secondary); margin:0;">
                支持 .xlsx 和 .csv 格式，自动识别宽表/长表
            </p>
        </div>
        """, unsafe_allow_html=True)

        uploaded = st.file_uploader(
            "选择 Excel 或 CSV 文件",
            type=["xlsx", "csv"],
            accept_multiple_files=False,
        )

        if uploaded:
            st.success(f"已上传：{uploaded.name}（{len(uploaded.getvalue()) / 1024:.1f} KB）")

            try:
                from backend.app.services.import_service import (
                    parse_csv_content, parse_excel_content, convert_to_diagnosis_requests,
                )

                content = uploaded.getvalue()
                suffix = Path(uploaded.name).suffix.lower()

                if suffix == ".csv":
                    raw_rows = parse_csv_content(content)
                else:
                    raw_rows = parse_excel_content(content)

                parsed = convert_to_diagnosis_requests(raw_rows)

                if not parsed:
                    st.warning("未解析到有效数据，请检查文件格式。")
                    return

                st.subheader(f"解析结果（{len(parsed)} 家企业）")

                # 预览表格
                preview_data = []
                for d in parsed:
                    p_names = [p["name"] for p in d.get("pollutants", [])]
                    preview_data.append({
                        "企业名称": d["enterprise_name"],
                        "行业": d["industry"],
                        "省份": d["province"],
                        "排放去向": d.get("discharge_type", ""),
                        "检测指标数": len(p_names),
                        "指标": ", ".join(p_names[:5]) + ("..." if len(p_names) > 5 else ""),
                    })
                st.dataframe(preview_data, use_container_width=True)

                # 转为请求
                requests = _convert_to_requests(parsed)

                if not requests:
                    st.warning("无有效的检测数据（所有企业的污染物检测值均为0）。")
                    return

                # 批量诊断
                st.divider()
                diag_mode = st.radio(
                    "诊断模式",
                    ["规则引擎（快速）", "AI 智能诊断（慢但详细）"],
                    horizontal=True,
                )
                use_ai = "AI" in diag_mode

                if st.button("开始批量诊断", type="primary", use_container_width=True):
                    progress = st.progress(0)
                    status_text = st.empty()
                    batch_results = []

                    for i, req in enumerate(requests):
                        status_text.text(f"正在诊断：{req.enterprise_name}（{i+1}/{len(requests)}）")
                        try:
                            if use_ai:
                                result = run_enhanced_diagnosis(req)
                            else:
                                result = run_diagnosis(req)
                                result.report_markdown = generate_report(result)
                            history_service.save_diagnosis(result)
                            batch_results.append((req, result, None))
                        except Exception as e:
                            batch_results.append((req, None, str(e)))
                        progress.progress((i + 1) / len(requests))

                    status_text.text("批量诊断完成！")
                    progress.progress(100)

                    # 展示汇总
                    st.divider()
                    st.subheader("批量诊断汇总")

                    summary_data = []
                    for req, result, error in batch_results:
                        if error:
                            summary_data.append({
                                "企业": req.enterprise_name,
                                "状态": "错误",
                                "风险等级": "-",
                                "达标": "-",
                                "超标": "-",
                                "详情": error,
                            })
                        else:
                            summary_data.append({
                                "企业": result.enterprise_name,
                                "状态": "完成",
                                "风险等级": result.overall_risk.value,
                                "达标": result.compliance_count,
                                "超标": result.exceed_count,
                                "详情": result.summary[:50] + "...",
                            })

                    st.dataframe(summary_data, use_container_width=True)

                    # 统计
                    ok_count = sum(1 for _, r, e in batch_results if r and not e)
                    err_count = sum(1 for _, r, e in batch_results if e)
                    high_risk = sum(1 for _, r, e in batch_results
                                    if r and r.overall_risk.value in ("高风险", "极高风险"))

                    col1, col2, col3 = st.columns(3)
                    col1.metric("成功", ok_count)
                    col2.metric("失败", err_count)
                    col3.metric("高风险企业", high_risk)

                    # 逐个展开查看
                    st.divider()
                    st.subheader("逐个查看详细结果")
                    for req, result, error in batch_results:
                        if result and not error:
                            with st.expander(
                                f"{result.enterprise_name} — {result.overall_risk.value}",
                                expanded=(result.overall_risk.value in ("高风险", "极高风险")),
                            ):
                                display_result(result, use_ai=use_ai)

            except ImportError as e:
                st.error(f"缺少依赖库：{e}")
                st.code("pip install openpyxl", language="bash")
            except Exception as e:
                st.error(f"解析失败：{e}")

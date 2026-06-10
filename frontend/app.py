"""
排放智查 - 工业废水排放标准合规诊断 Agent
Streamlit 前端 v3.0（模块化重构）
"""
import streamlit as st
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.services.rule_engine import run_diagnosis
from backend.app.services.diagnosis_service import run_enhanced_diagnosis
from backend.app.services.report_generator import generate_report
from backend.app.services import rag_service, llm_service
from backend.app.models.data_models import DiagnosisRequest, PollutantInput
from frontend.components.shared import (
    inject_custom_css, render_sidebar, display_result,
)

# ==================== 页面配置 ====================
st.set_page_config(
    page_title="排放智查 - 废水合规诊断",
    page_icon="🌊",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_custom_css()


# ==================== 表单工具函数 ====================
def create_diagnosis_request(form_data: dict) -> DiagnosisRequest:
    enabled = [
        PollutantInput(name=r["name"], value=r["value"], unit=r["unit"])
        for r in form_data["pollutant_rows"]
        if r["enabled"] and r["value"] > 0
    ]
    return DiagnosisRequest(
        enterprise_name=form_data["enterprise_name"],
        industry=form_data["industry"],
        province=form_data["province"],
        city=form_data.get("city"),
        discharge_port=form_data["discharge_port"],
        discharge_type=form_data["discharge_type"],
        detection_date=form_data.get("detection_date"),
        pollutants=enabled,
    )


# ==================== 页面：合规诊断 ====================
def render_diagnosis_page():
    st.markdown("""
    <div class="hero-banner fade-in-up">
        <h1 style="margin:0; font-size:1.8rem;">废水排放合规诊断</h1>
        <p style="margin:0.4rem 0 0 0; opacity:0.85; font-size:0.95rem;">
            输入企业信息和检测数据，自动匹配标准、判断合规风险、生成整改建议
        </p>
    </div>
    """, unsafe_allow_html=True)

    tab1, tab2 = st.tabs(["手动录入", "加载示例数据"])

    with tab1:
        render_manual_input()

    with tab2:
        render_sample_input()


def render_manual_input():
    st.subheader("企业信息")
    col1, col2 = st.columns(2)
    with col1:
        enterprise_name = st.text_input("企业名称", value="某化工有限公司", key="manual_name")
        industries = ["化工", "纺织", "造纸", "食品", "制药", "电镀", "冶金", "机械制造",
                      "石油化学", "合成树脂", "发酵类制药", "合成氨", "磷肥", "制浆造纸",
                      "钢铁", "煤炭", "啤酒", "肉类加工", "油墨", "味精", "合成革",
                      "淀粉", "发酵酒精", "白酒", "乳制品", "城镇污水处理厂", "其他工业"]
        industry = st.selectbox("行业类型", industries, key="manual_industry")
        province = st.selectbox("省份", [
            "北京", "天津", "河北", "山西", "内蒙古", "辽宁", "吉林", "黑龙江",
            "上海", "江苏", "浙江", "安徽", "福建", "江西", "山东",
            "河南", "湖北", "湖南", "广东", "广西", "海南",
            "重庆", "四川", "贵州", "云南", "西藏",
            "陕西", "甘肃", "青海", "宁夏", "新疆"
        ], key="manual_province")
    with col2:
        city = st.text_input("城市", value="", key="manual_city")
        discharge_port = st.text_input("排放口编号", value="DW001", key="manual_port")
        discharge_type = st.selectbox("排放去向", [
            "排入地表水III类水域", "排入地表水IV、V类水域",
            "排入城镇下水道", "排入城镇污水处理厂",
        ], key="manual_discharge")
        detection_date = st.date_input("检测日期", key="manual_date")

    st.divider()
    st.subheader("检测数据")

    common_pollutants = [
        ("COD", "mg/L"), ("BOD5", "mg/L"), ("SS", "mg/L"),
        ("NH3-N", "mg/L"), ("TP", "mg/L"), ("TN", "mg/L"),
        ("pH", "-"), ("石油类", "mg/L"), ("总铬", "mg/L"),
        ("六价铬", "mg/L"), ("总镍", "mg/L"), ("总镉", "mg/L"),
        ("总铅", "mg/L"), ("总汞", "mg/L"), ("总砷", "mg/L"),
        ("色度", "倍"), ("硫化物", "mg/L"), ("挥发酚", "mg/L"),
    ]

    if "pollutant_rows" not in st.session_state:
        st.session_state.pollutant_rows = [
            {"name": "COD", "value": 0.0, "unit": "mg/L", "enabled": True},
            {"name": "NH3-N", "value": 0.0, "unit": "mg/L", "enabled": True},
            {"name": "pH", "value": 7.0, "unit": "-", "enabled": True},
            {"name": "SS", "value": 0.0, "unit": "mg/L", "enabled": True},
            {"name": "TP", "value": 0.0, "unit": "mg/L", "enabled": True},
            {"name": "TN", "value": 0.0, "unit": "mg/L", "enabled": False},
            {"name": "石油类", "value": 0.0, "unit": "mg/L", "enabled": False},
            {"name": "色度", "value": 0.0, "unit": "倍", "enabled": False},
        ]

    col_header = st.columns([1, 3, 2, 1])
    col_header[0].markdown("**启用**")
    col_header[1].markdown("**污染物**")
    col_header[2].markdown("**检测值**")
    col_header[3].markdown("**单位**")

    for i, row in enumerate(st.session_state.pollutant_rows):
        cols = st.columns([1, 3, 2, 1])
        with cols[0]:
            row["enabled"] = st.checkbox("", value=row["enabled"], key=f"en_{i}", label_visibility="collapsed")
        with cols[1]:
            name_opts = [p[0] for p in common_pollutants]
            idx = name_opts.index(row["name"]) if row["name"] in name_opts else 0
            selected = st.selectbox("", name_opts, index=idx, key=f"nm_{i}", label_visibility="collapsed")
            row["name"] = selected
            row["unit"] = next((p[1] for p in common_pollutants if p[0] == selected), "mg/L")
        with cols[2]:
            step = 0.1 if row["name"] == "pH" else 1.0
            row["value"] = st.number_input("", value=row["value"], min_value=0.0, step=step,
                                           format="%.2f", key=f"vl_{i}", label_visibility="collapsed")
        with cols[3]:
            st.caption(row["unit"])

    col_btn1, col_btn2, col_btn3 = st.columns(3)
    with col_btn1:
        if st.button("➕ 添加指标", use_container_width=True):
            st.session_state.pollutant_rows.append({"name": "COD", "value": 0.0, "unit": "mg/L", "enabled": True})
            st.rerun()
    with col_btn2:
        if len(st.session_state.pollutant_rows) > 1 and st.button("➖ 删除最后一行", use_container_width=True):
            st.session_state.pollutant_rows.pop()
            st.rerun()
    with col_btn3:
        if st.button("🔄 清空重置", use_container_width=True):
            st.session_state.pollutant_rows = [
                {"name": "COD", "value": 0.0, "unit": "mg/L", "enabled": True},
                {"name": "NH3-N", "value": 0.0, "unit": "mg/L", "enabled": True},
                {"name": "pH", "value": 7.0, "unit": "-", "enabled": True},
            ]
            st.rerun()

    st.divider()

    col_diag1, col_diag2 = st.columns(2)
    with col_diag1:
        btn_rule = st.button("⚙️ 规则引擎诊断", use_container_width=True, type="secondary",
                             help="基于标准限值精确计算，不调用大模型")
    with col_diag2:
        btn_ai = st.button("🤖 AI 智能诊断", use_container_width=True, type="primary",
                           help="规则引擎 + RAG标准检索 + LLM智能分析")

    if btn_rule or btn_ai:
        form_data = {
            "enterprise_name": enterprise_name, "industry": industry,
            "province": province, "city": city, "discharge_port": discharge_port,
            "discharge_type": discharge_type, "detection_date": str(detection_date),
            "pollutant_rows": st.session_state.pollutant_rows,
        }
        request = create_diagnosis_request(form_data)
        if not request.pollutants:
            st.error("请至少输入一项污染物的检测值（大于0）。")
            return

        if btn_ai and not llm_service.is_llm_available():
            st.warning("LLM 未配置，将使用规则引擎 + RAG 检索模式。可在「系统配置」页面设置 API Key。")

        with st.spinner("正在诊断中..."):
            if btn_ai:
                result = run_enhanced_diagnosis(request)
                display_result(result, use_ai=True)
            else:
                result = run_diagnosis(request)
                result.report_markdown = generate_report(result)
                display_result(result, use_ai=False)


def render_sample_input():
    samples_path = PROJECT_ROOT / "data" / "samples" / "sample_enterprises.json"
    if not samples_path.exists():
        st.error("示例数据文件不存在")
        return

    with open(samples_path, "r", encoding="utf-8") as f:
        samples = json.load(f)

    selected = st.selectbox(
        "选择示例企业",
        samples,
        format_func=lambda s: f"{s['id']} — {s['enterprise_name']}（{s['industry']}·{s['description']}）",
        key="sample_select",
    )

    if selected:
        col_a, col_b = st.columns(2)
        with col_a:
            st.markdown(f"**企业**：{selected['enterprise_name']}")
            st.markdown(f"**行业**：{selected['industry']}  |  **地区**：{selected['province']} {selected.get('city', '')}")
        with col_b:
            st.markdown(f"**排放去向**：{selected['discharge_type']}")
            st.markdown(f"**排放口**：{selected['discharge_port']}  |  **检测日期**：{selected.get('detection_date', '-')}")
        st.caption(selected['description'])

        st.dataframe(
            [{"污染物": p["name"], "检测值": p["value"], "单位": p["unit"]} for p in selected["pollutants"]],
            use_container_width=True,
        )

        col_s1, col_s2 = st.columns(2)
        with col_s1:
            btn_s_rule = st.button("⚙️ 规则诊断", use_container_width=True, key="s_rule", type="secondary")
        with col_s2:
            btn_s_ai = st.button("🤖 AI 智能诊断", use_container_width=True, key="s_ai", type="primary")

        if btn_s_rule or btn_s_ai:
            request = DiagnosisRequest(
                enterprise_name=selected["enterprise_name"],
                industry=selected["industry"],
                province=selected["province"],
                city=selected.get("city"),
                discharge_port=selected["discharge_port"],
                discharge_type=selected["discharge_type"],
                detection_date=selected.get("detection_date"),
                pollutants=[PollutantInput(**p) for p in selected["pollutants"]],
            )
            with st.spinner("正在诊断中..."):
                if btn_s_ai:
                    result = run_enhanced_diagnosis(request)
                    display_result(result, use_ai=True)
                else:
                    result = run_diagnosis(request)
                    result.report_markdown = generate_report(result)
                    display_result(result, use_ai=False)


# ==================== 页面：知识库管理 ====================
def render_knowledge_base_page():
    st.markdown("""
    <div class="hero-banner fade-in-up">
        <h1 style="margin:0; font-size:1.8rem;">知识库管理</h1>
        <p style="margin:0.4rem 0 0 0; opacity:0.85; font-size:0.95rem;">
            上传环保法规、行业标准、技术文档等，扩展系统知识库
        </p>
    </div>
    """, unsafe_allow_html=True)

    tab_upload, tab_list, tab_index = st.tabs(["上传文档", "文档列表", "索引管理"])

    with tab_upload:
        st.subheader("上传新文档")
        st.markdown("支持格式：**PDF**、**Word (DOCX)**、**TXT**、**Markdown**、**JSON（标准格式）**")

        uploaded_file = st.file_uploader(
            "选择文件",
            type=["pdf", "docx", "txt", "md", "json"],
            accept_multiple_files=False,
        )

        if uploaded_file:
            col1, col2 = st.columns([1, 3])
            with col1:
                st.metric("文件名", uploaded_file.name)
            with col2:
                st.metric("大小", f"{len(uploaded_file.getvalue()) / 1024:.1f} KB")

            if st.button("开始索引", type="primary", use_container_width=True):
                uploads_dir = PROJECT_ROOT / "data" / "uploads"
                uploads_dir.mkdir(parents=True, exist_ok=True)
                file_path = uploads_dir / uploaded_file.name

                with open(file_path, "wb") as f:
                    f.write(uploaded_file.getvalue())

                with st.spinner("正在解析和索引..."):
                    try:
                        result = rag_service.index_document(file_path)
                        if result.get("status") == "empty":
                            st.warning("文档内容为空，未生成索引。")
                        else:
                            st.success(f"索引成功！共切分 {result.get('chunks', 0)} 个文档块。")
                    except Exception as e:
                        st.error(f"索引失败：{e}")

    with tab_list:
        st.subheader("已索引文档")
        docs = rag_service.list_indexed_documents()

        if not docs:
            st.info("暂无通用文档索引。请在「上传文档」页面添加。")
        else:
            st.markdown(f"共 **{len(docs)}** 个文件")
            for d in docs:
                with st.container():
                    col1, col2, col3 = st.columns([3, 1, 1])
                    col1.markdown(f"**{d['source_file']}**")
                    col2.caption(f"{d['chunks']} 个块")
                    if col3.button("🗑️ 删除", key=f"del_{d['source_file']}"):
                        result = rag_service.delete_document(d["source_file"])
                        if result["status"] == "ok":
                            st.success(f"已删除 {d['source_file']}")
                            st.rerun()
                        else:
                            st.error(f"删除失败：{result.get('detail')}")

    with tab_index:
        st.subheader("索引管理")
        from frontend.components.shared import get_rag_status
        std_count, doc_count = get_rag_status()
        col1, col2 = st.columns(2)
        col1.metric("标准索引文档数", std_count)
        col2.metric("通用文档索引数", doc_count)

        st.divider()

        if st.button("重建标准索引", use_container_width=True):
            with st.spinner("正在重建标准索引..."):
                count = rag_service.build_standards_index()
                st.success(f"标准索引重建完成！共 {count} 条。")

        if st.button("重建通用文档索引", use_container_width=True):
            with st.spinner("正在重建文档索引..."):
                result = rag_service.index_all_uploads()
                st.success(f"文档索引重建完成！共索引 {result.get('total_chunks', 0)} 条")

        if st.button("清空通用文档索引", use_container_width=True, type="secondary"):
            rag_service.clear_documents_index()
            st.success("通用文档索引已清空。")
            st.rerun()


# ==================== 页面：RAG检索调试 ====================
def render_rag_debug_page():
    st.markdown("""
    <div class="hero-banner fade-in-up">
        <h1 style="margin:0; font-size:1.8rem;">RAG 检索调试</h1>
        <p style="margin:0.4rem 0 0 0; opacity:0.85; font-size:0.95rem;">
            测试向量检索效果，查看检索结果和 relevance 分数
        </p>
    </div>
    """, unsafe_allow_html=True)

    query = st.text_input("输入测试查询", value="COD 超标如何处理", key="rag_query")
    n_results = st.slider("返回结果数", min_value=1, max_value=10, value=5)

    col1, col2, col3 = st.columns(3)
    use_bm25 = col1.toggle("启用 BM25", value=True)
    use_rerank = col2.toggle("启用重排序", value=True)
    use_standards = col3.toggle("同时检索标准库", value=True)

    if st.button("执行检索", type="primary", use_container_width=True):
        with st.spinner("检索中..."):
            results = rag_service.hybrid_retrieve(query, n_results=n_results, use_bm25=use_bm25, rerank=use_rerank)

            if use_standards:
                std_results = rag_service._vector_search(
                    rag_service._get_standards_collection(),
                    query, n_results=n_results,
                )
                seen = {r["text"][:100] for r in results}
                for r in std_results:
                    key = r["text"][:100]
                    if key not in seen:
                        seen.add(key)
                        r["source"] = r.get("source", "standard_vector")
                        results.append(r)
                results.sort(key=lambda x: x.get("relevance", 0), reverse=True)
                results = results[:n_results]

            st.subheader(f"检索结果（{len(results)} 条）")
            for i, r in enumerate(results, 1):
                with st.container():
                    source_badge = {
                        "vector": "向量",
                        "bm25": "BM25",
                        "standard_vector": "标准库",
                    }.get(r.get("source", "vector"), "未知")

                    st.markdown(f"**{i}.** [{source_badge}]  相关度：`{r.get('relevance', 0):.4f}`")
                    with st.expander("查看内容"):
                        st.markdown(f"```\n{r['text'][:800]}\n```")
                        st.json(r.get("metadata", {}))


# ==================== 页面：系统配置 ====================
def render_config_page():
    import os
    st.markdown("""
    <div class="hero-banner fade-in-up">
        <h1 style="margin:0; font-size:1.8rem;">系统配置</h1>
        <p style="margin:0.4rem 0 0 0; opacity:0.85; font-size:0.95rem;">
            配置大模型 API 和 RAG 向量索引
        </p>
    </div>
    """, unsafe_allow_html=True)

    st.subheader("大模型配置")
    st.markdown("支持所有 OpenAI 兼容 API（DeepSeek、OpenAI、通义千问、本地模型等）")

    col1, col2 = st.columns(2)
    with col1:
        api_key = st.text_input(
            "API Key",
            value=os.environ.get("LLM_API_KEY", os.environ.get("OPENAI_API_KEY", "")),
            type="password",
        )
        base_url = st.text_input(
            "API Base URL",
            value=os.environ.get("LLM_BASE_URL", os.environ.get("OPENAI_BASE_URL", "https://api.deepseek.com")),
        )
    with col2:
        model = st.text_input(
            "模型名称",
            value=os.environ.get("LLM_MODEL", "deepseek-chat"),
        )

    if st.button("保存 LLM 配置", type="primary", use_container_width=True):
        os.environ["LLM_API_KEY"] = api_key
        os.environ["LLM_BASE_URL"] = base_url
        os.environ["LLM_MODEL"] = model
        llm_service._client = None
        llm_service.LLM_API_KEY = api_key
        llm_service.LLM_BASE_URL = base_url
        llm_service.LLM_MODEL = model
        st.success(f"LLM 配置已保存！模型：{model}")

        if llm_service.is_llm_available():
            st.success("LLM 连接成功！")
        else:
            st.error("LLM 连接失败，请检查 API Key 和 Base URL。")

    st.divider()

    st.subheader("RAG 向量索引")
    from frontend.components.shared import get_rag_status
    std_count, doc_count = get_rag_status()
    col1, col2 = st.columns(2)
    col1.metric("标准索引文档数", std_count)
    col2.metric("通用文档索引数", doc_count)

    if st.button("重建全部 RAG 索引", use_container_width=True):
        with st.spinner("正在构建向量索引..."):
            try:
                result = rag_service.build_index()
                st.success(f"索引构建完成！标准库 {result.get('standards_chunks', 0)} 条，文档库 {result.get('documents_chunks', 0)} 条")
            except Exception as e:
                st.error(f"索引构建失败：{e}")


# ==================== 页面：关于系统 ====================
def render_about_page():
    st.markdown("""
    <div class="hero-banner fade-in-up">
        <h1 style="margin:0; font-size:1.8rem;">关于「排放智查」</h1>
        <p style="margin:0.4rem 0 0 0; opacity:0.85; font-size:0.95rem;">
            工业废水排放标准合规智能诊断系统
        </p>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("""
    ### 系统简介

    **排放智查** 是面向工业企业、环保管理人员和第三方环保服务机构的智能合规诊断 Agent。

    ### 技术架构

    ```
    用户输入检测数据
          ↓
    结构化数据解析（识别污染物名称、检测值、单位、别名）
          ↓
    排放标准匹配（根据行业 + 排放去向 → 匹配标准和等级）
          ↓
    规则计算引擎（检测值 vs 限值 → 达标/临界/超标 + 超标倍数）
          ↓
    混合检索（向量 + BM25 + 查询扩展 → 语义检索）
          ↓
    LLM 智能分析（可选，综合规则结果 + RAG上下文 → 生成专业解释）
          ↓
    报告生成（合规诊断报告 + Markdown/PDF 导出）
    ```

    ### 核心能力

    | 模块 | 说明 |
    |---|---|
    | 规则引擎 | 基于标准限值精确计算，零误差 |
    | 混合检索 | ChromaDB 向量检索 + BM25 稀疏检索 + 查询扩展 + 重排序 |
    | 知识库 | 支持 PDF/DOCX/TXT/MD/JSON 多格式文档上传 |
    | LLM 分析 | 生成专业自然语言解释和建议 |
    | 批量导入 | 支持 Excel/CSV 文件批量导入检测数据 |
    | 历史记录 | 自动保存诊断结果，支持回溯和统计分析 |
    | 报告导出 | Markdown + PDF 双格式导出 |
    """)


# ==================== 路由 ====================
page = render_sidebar()

if page == "合规诊断":
    render_diagnosis_page()
elif page == "批量导入":
    from frontend.pages.batch_import import render as render_batch
    render_batch()
elif page == "诊断历史":
    from frontend.pages.history import render as render_history
    render_history()
elif page == "示例演示":
    render_sample_input()
elif page == "知识库管理":
    render_knowledge_base_page()
elif page == "RAG检索调试":
    render_rag_debug_page()
elif page == "系统配置":
    render_config_page()
elif page == "关于系统":
    render_about_page()

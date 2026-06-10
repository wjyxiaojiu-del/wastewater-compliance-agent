"""前端共享样式和工具函数"""
import streamlit as st
from backend.app.services import rag_service, llm_service

_css_injected = False


def inject_custom_css():
    global _css_injected
    if _css_injected:
        return
    _css_injected = True
    st.markdown("""
    <style>
    /* ========================================
       排放智查 — 蓝绿色水系主题 UI
       ======================================== */
    :root {
        --wa-primary: #0891b2;
        --wa-primary-light: #22d3ee;
        --wa-primary-dark: #0e7490;
        --wa-gradient: linear-gradient(135deg, #0891b2 0%, #0d9488 100%);
        --wa-gradient-light: linear-gradient(135deg, #ecfeff 0%, #f0fdfa 100%);
        --wa-surface: #ffffff;
        --wa-bg: #f0f9ff;
        --wa-text: #1e293b;
        --wa-text-secondary: #64748b;
        --wa-border: #e2e8f0;
        --wa-risk-green: #10b981;
        --wa-risk-orange: #f59e0b;
        --wa-risk-red: #ef4444;
        --primary: #0891b2;
        --primary-light: #22d3ee;
        --primary-dark: #0e7490;
        --risk-low: #10b981;
        --risk-medium: #f59e0b;
        --risk-high: #ef4444;
        --risk-critical: #dc2626;
    }

    /* --- 全局字体 --- */
    html, body, [class*="css"] {
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC",
                     "Hiragino Sans GB", "Microsoft YaHei", "Helvetica Neue",
                     Helvetica, Arial, sans-serif;
        -webkit-font-smoothing: antialiased;
    }

    /* --- 主内容区 --- */
    .block-container {
        padding-top: 1.5rem !important;
        padding-bottom: 2rem;
    }
    section[data-testid="stSidebar"] > div {
        background: linear-gradient(180deg, #0a1628 0%, #0f2035 30%, #0d2137 100%) !important;
    }
    section[data-testid="stSidebar"] .stMarkdown p,
    section[data-testid="stSidebar"] .stMarkdown li,
    section[data-testid="stSidebar"] .stMarkdown span,
    section[data-testid="stSidebar"] .stCaption,
    section[data-testid="stSidebar"] small {
        color: rgba(148, 180, 210, 0.85) !important;
    }
    section[data-testid="stSidebar"] .stMarkdown strong {
        color: rgba(190, 215, 240, 0.95) !important;
    }

    /* --- Tabs --- */
    .stTabs [data-baseweb="tab-list"] {
        gap: 0.5rem;
        border-bottom: 1px solid rgba(8, 145, 178, 0.15);
    }
    .stTabs [data-baseweb="tab"] {
        padding: 0.6rem 1.2rem;
        border-radius: 8px 8px 0 0;
        font-weight: 500;
        transition: all 0.2s ease;
    }
    .stTabs [data-baseweb="tab-highlight"] {
        background: linear-gradient(90deg, var(--primary), var(--primary-dark)) !important;
        height: 3px !important;
    }
    .stTabs [data-baseweb="tab"][aria-selected="true"] {
        background: linear-gradient(180deg, rgba(8,145,178,0.08) 0%, rgba(8,145,178,0.02) 100%);
    }

    /* --- Buttons --- */
    button[kind="primary"],
    .stButton > button[data-testid="stBaseButton-primary"] {
        background: linear-gradient(135deg, var(--primary) 0%, var(--primary-dark) 100%) !important;
        border: none !important;
        border-radius: 10px !important;
        padding: 0.55rem 1.5rem !important;
        font-weight: 600 !important;
        letter-spacing: 0.3px;
        transition: all 0.25s ease !important;
        box-shadow: 0 4px 14px rgba(8,145,178,0.25) !important;
    }
    button[kind="primary"]:hover,
    .stButton > button[data-testid="stBaseButton-primary"]:hover {
        transform: translateY(-1px);
        box-shadow: 0 6px 20px rgba(8,145,178,0.35) !important;
    }
    .stButton > button[data-testid="stBaseButton-secondary"] {
        border: 1.5px solid rgba(8,145,178,0.3) !important;
        border-radius: 10px !important;
        color: var(--primary) !important;
        transition: all 0.2s ease !important;
    }
    .stButton > button[data-testid="stBaseButton-secondary"]:hover {
        background: rgba(8,145,178,0.06) !important;
        border-color: var(--primary) !important;
    }

    /* --- Download buttons --- */
    .stDownloadButton > button {
        background: linear-gradient(135deg, var(--primary) 0%, var(--primary-dark) 100%) !important;
        border: none !important;
        border-radius: 10px !important;
        color: white !important;
        font-weight: 600 !important;
        padding: 0.5rem 1.2rem !important;
        box-shadow: 0 3px 12px rgba(8,145,178,0.25) !important;
        transition: all 0.25s ease !important;
    }
    .stDownloadButton > button:hover {
        transform: translateY(-1px);
        box-shadow: 0 5px 18px rgba(8,145,178,0.35) !important;
    }

    /* --- Expander --- */
    div[data-testid="stExpander"] {
        border: 1px solid rgba(8,145,178,0.12) !important;
        border-radius: 12px !important;
        overflow: hidden;
        transition: box-shadow 0.2s ease;
    }
    div[data-testid="stExpander"]:hover {
        box-shadow: 0 4px 16px rgba(0,0,0,0.06);
    }
    div[data-testid="stExpander"] summary {
        font-weight: 500;
        padding: 0.8rem 1rem !important;
    }
    div[data-testid="stExpander"][open] {
        border-color: rgba(8,145,178,0.25) !important;
    }

    /* --- Info / Warning / Error / Success boxes --- */
    div[data-testid="stAlert"] {
        border-radius: 10px !important;
        border-width: 0 !important;
        padding: 0.9rem 1.1rem !important;
    }

    /* --- Dividers --- */
    hr {
        border: none;
        height: 1px;
        background: linear-gradient(90deg, transparent, rgba(8,145,178,0.2), transparent);
        margin: 1.5rem 0;
    }

    /* --- Inputs --- */
    div[data-baseweb="input"] > div,
    div[data-baseweb="select"] > div,
    div[data-baseweb="textarea"] > div {
        border-radius: 10px !important;
        transition: border-color 0.2s ease, box-shadow 0.2s ease !important;
    }
    div[data-baseweb="input"] > div:focus-within,
    div[data-baseweb="select"] > div:focus-within,
    div[data-baseweb="textarea"] > div:focus-within {
        border-color: var(--primary) !important;
        box-shadow: 0 0 0 2px rgba(8,145,178,0.12) !important;
    }

    /* --- Radio / Checkbox --- */
    div[role="radiogroup"] label,
    div[data-testid="stCheckbox"] label {
        border-radius: 8px;
        padding: 0.3rem 0.6rem;
        transition: background 0.15s ease;
    }
    div[role="radiogroup"] label:hover,
    div[data-testid="stCheckbox"] label:hover {
        background: rgba(8,145,178,0.05);
    }

    /* --- Progress bar --- */
    div[data-testid="stProgress"] > div > div {
        background: linear-gradient(90deg, var(--primary), var(--primary-light)) !important;
        border-radius: 10px !important;
    }
    div[data-testid="stProgress"] > div {
        border-radius: 10px !important;
    }

    /* --- AI / Rule badges --- */
    .ai-badge {
        background: linear-gradient(135deg, #8b5cf6 0%, #a855f7 100%);
        color: white; padding: 2px 10px; border-radius: 20px;
        font-size: 0.72rem; font-weight: 600; display: inline-block;
    }
    .rule-badge {
        background: linear-gradient(135deg, var(--primary) 0%, var(--primary-dark) 100%);
        color: white; padding: 2px 10px; border-radius: 20px;
        font-size: 0.72rem; font-weight: 600; display: inline-block;
    }

    /* --- Metric cards (default st.metric) --- */
    [data-testid="stMetric"] {
        background: linear-gradient(135deg, #f0f9ff 0%, #f8fafc 100%);
        border: 1px solid transparent;
        border-image: linear-gradient(135deg, var(--primary), var(--primary-light)) 1;
        border-radius: 0;
        padding: 1rem;
        position: relative;
    }
    [data-testid="stMetric"]::before {
        content: '';
        position: absolute; top: 0; left: 0; bottom: 0;
        width: 4px;
        background: linear-gradient(180deg, var(--primary), var(--primary-dark));
        border-radius: 2px 0 0 2px;
    }
    [data-testid="stMetricLabel"] {
        font-size: 0.82rem !important;
        font-weight: 500 !important;
        letter-spacing: 0.3px;
    }
    [data-testid="stMetricValue"] {
        font-size: 1.6rem !important;
        font-weight: 700 !important;
        background: linear-gradient(135deg, var(--primary), var(--primary-dark));
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
    }

    /* --- Doc cards --- */
    .doc-card {
        background: white;
        border: 1px solid rgba(8,145,178,0.12);
        border-radius: 12px;
        padding: 1rem 1.2rem;
        margin-bottom: 0.7rem;
        transition: all 0.2s ease;
        box-shadow: 0 2px 8px rgba(0,0,0,0.04);
    }
    .doc-card:hover {
        box-shadow: 0 4px 16px rgba(8,145,178,0.12);
        transform: translateY(-1px);
    }

    /* --- History record cards --- */
    .history-card {
        background: white;
        border: 1px solid #e8ecf1;
        border-left: 4px solid var(--primary);
        border-radius: 10px;
        padding: 1rem 1.2rem;
        margin-bottom: 0.8rem;
        transition: all 0.2s ease;
        box-shadow: 0 2px 8px rgba(0,0,0,0.04);
    }
    .history-card:hover {
        box-shadow: 0 4px 16px rgba(0,0,0,0.08);
        transform: translateY(-1px);
    }
    .history-card.risk-low    { border-left-color: var(--risk-low); }
    .history-card.risk-medium { border-left-color: var(--risk-medium); }
    .history-card.risk-high   { border-left-color: var(--risk-high); }
    .history-card.risk-critical { border-left-color: var(--risk-critical); }

    /* --- Risk badges --- */
    .risk-badge {
        display: inline-block;
        padding: 2px 12px;
        border-radius: 20px;
        font-size: 0.78rem;
        font-weight: 600;
        letter-spacing: 0.3px;
    }
    .risk-badge.risk-low      { background: #ecfdf5; color: #059669; border: 1px solid #a7f3d0; }
    .risk-badge.risk-medium   { background: #fffbeb; color: #d97706; border: 1px solid #fde68a; }
    .risk-badge.risk-high     { background: #fef2f2; color: #dc2626; border: 1px solid #fecaca; }
    .risk-badge.risk-critical { background: #fef2f2; color: #dc2626; border: 1px solid #fca5a5; }

    /* --- Report download area --- */
    .report-download-area {
        background: linear-gradient(135deg, #f0f9ff 0%, #f0fdf4 100%);
        border: 1px solid rgba(8,145,178,0.15);
        border-radius: 14px;
        padding: 1.5rem;
        margin: 1rem 0;
    }

    /* --- Upload drop zone --- */
    .upload-drop-zone {
        border: 2px dashed rgba(8,145,178,0.3);
        border-radius: 14px;
        padding: 2.5rem;
        text-align: center;
        background: linear-gradient(135deg, rgba(8,145,178,0.03) 0%, rgba(13,148,136,0.03) 100%);
        transition: all 0.2s ease;
        margin-bottom: 1rem;
    }
    .upload-drop-zone:hover {
        border-color: var(--primary);
        background: rgba(8,145,178,0.05);
    }

    /* --- Template download cards --- */
    .template-card {
        background: white;
        border: 1px solid rgba(8,145,178,0.15);
        border-radius: 14px;
        padding: 1.5rem;
        text-align: center;
        transition: all 0.25s ease;
        box-shadow: 0 2px 10px rgba(0,0,0,0.04);
        height: 100%;
    }
    .template-card:hover {
        border-color: var(--primary);
        box-shadow: 0 6px 20px rgba(8,145,178,0.15);
        transform: translateY(-2px);
    }
    .template-card h4 {
        color: var(--primary);
        margin-bottom: 0.5rem;
    }

    /* --- Card-in-card refinement --- */
    div[data-testid="stVerticalBlock"] > div[data-testid="stVerticalBlock"] {
        border-radius: 12px;
    }

    /* --- Table refinements --- */
    div[data-testid="stDataFrame"] {
        border-radius: 10px !important;
        overflow: hidden;
        border: 1px solid rgba(8,145,178,0.1);
    }

    /* --- Sidebar scrollbar --- */
    section[data-testid="stSidebar"] ::-webkit-scrollbar {
        width: 5px;
    }
    section[data-testid="stSidebar"] ::-webkit-scrollbar-track {
        background: transparent;
    }
    section[data-testid="stSidebar"] ::-webkit-scrollbar-thumb {
        background: rgba(100,140,180,0.3);
        border-radius: 10px;
    }
    section[data-testid="stSidebar"] ::-webkit-scrollbar-thumb:hover {
        background: rgba(100,140,180,0.5);
    }

    /* --- Main area scrollbar --- */
    ::-webkit-scrollbar { width: 7px; }
    ::-webkit-scrollbar-track { background: transparent; }
    ::-webkit-scrollbar-thumb {
        background: rgba(8,145,178,0.2);
        border-radius: 10px;
    }
    ::-webkit-scrollbar-thumb:hover {
        background: rgba(8,145,178,0.35);
    }

    /* --- Hero banner --- */
    .hero-banner {
        background: linear-gradient(135deg, #0891b2 0%, #0d9488 50%, #0891b2 100%);
        background-size: 200% 200%;
        color: white;
        padding: 1.5rem 2rem;
        border-radius: 16px;
        margin-bottom: 1.5rem;
        box-shadow: 0 4px 20px rgba(8, 145, 178, 0.3);
        position: relative;
        overflow: hidden;
    }
    .hero-banner::before {
        content: '';
        position: absolute; top: -50%; right: -50%;
        width: 100%; height: 200%;
        background: radial-gradient(circle, rgba(255,255,255,0.08) 0%, transparent 70%);
        pointer-events: none;
    }
    .hero-banner h1 { text-shadow: 0 2px 4px rgba(0,0,0,0.1); }

    /* --- Sidebar styles --- */
    .sidebar-section-title {
        font-size: 0.7rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 1.5px;
        color: rgba(8, 145, 178, 0.7) !important;
        margin: 1rem 0 0.5rem 0;
    }
    .sidebar-status-card {
        background: rgba(255, 255, 255, 0.04);
        border: 1px solid rgba(8, 145, 178, 0.15);
        border-radius: 10px;
        padding: 0.8rem 1rem;
        margin-bottom: 0.5rem;
        font-size: 0.82rem;
    }
    .sidebar-divider {
        height: 1px;
        background: linear-gradient(90deg, transparent, rgba(8, 145, 178, 0.2), transparent);
        margin: 0.8rem 0;
    }
    .status-indicator {
        font-size: 0.78rem;
        font-weight: 500;
    }

    /* --- Animation keyframes --- */
    @keyframes fadeInUp {
        from { opacity: 0; transform: translateY(8px); }
        to   { opacity: 1; transform: translateY(0); }
    }
    .fade-in-up {
        animation: fadeInUp 0.4s ease-out;
    }

    /* --- Status pulse animation --- */
    @keyframes statusPulse {
        0% { opacity: 1; }
        50% { opacity: 0.6; }
        100% { opacity: 1; }
    }
    </style>
    """, unsafe_allow_html=True)


@st.cache_data(ttl=10)  # 缓存10秒，避免重复查询
def get_rag_status():
    try:
        std_col = rag_service._get_standards_collection()
        doc_col = rag_service._get_documents_collection()
        return std_col.count(), doc_col.count()
    except Exception:
        return 0, 0


def display_pollutant_result(r, index: int, use_ai: bool):
    risk_colors = {
        "达标": "green", "临界风险": "orange",
        "轻度超标": "orange", "中度超标": "red", "严重超标": "red",
    }
    risk_classes = {
        "达标": "risk-low", "临界风险": "risk-medium",
        "轻度超标": "risk-medium", "中度超标": "risk-high", "严重超标": "risk-critical",
    }
    color = risk_colors.get(r.risk_level.value, "gray")
    risk_cls = risk_classes.get(r.risk_level.value, "")
    badge = '<span class="ai-badge">AI</span>' if use_ai else '<span class="rule-badge">规则</span>'
    risk_badge = f'<span class="risk-badge {risk_cls}">{r.risk_level.value}</span>'

    label = (
        f"{risk_badge} {r.full_name} — "
        f"检测值 {r.detected_value}{r.unit} / 限值 {r.limit_value}  {badge}"
    )

    with st.expander(label, expanded=(r.risk_level.value not in ("达标",))):
        if r.exceed_ratio > 0:
            st.markdown(f"**超标倍数**：{r.exceed_ratio:.2f}（{r.exceed_ratio:.1%}）")
        st.markdown(f"**判定分析**：{r.explanation}")
        if r.treatment_suggestions and r.risk_level.value not in ("达标", "临界风险"):
            st.markdown("**治理建议**：")
            for j, s in enumerate(r.treatment_suggestions, 1):
                st.markdown(f"  {j}. {s}")


def display_result(result, use_ai: bool = False):
    st.divider()
    st.subheader("诊断结果")

    risk_classes = {"低风险": "risk-low", "中等风险": "risk-medium", "高风险": "risk-high", "极高风险": "risk-critical"}

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("综合风险", result.overall_risk.value)
    col2.metric("达标项数", result.compliance_count)
    col3.metric("临界风险", result.warning_count)
    col4.metric("超标项数", result.exceed_count)

    badge = '<span class="ai-badge">AI 智能分析</span>' if use_ai else '<span class="rule-badge">规则引擎</span>'
    risk_cls = risk_classes.get(result.overall_risk.value, "")
    st.markdown(f"{badge} <span class='risk-badge {risk_cls}'>{result.overall_risk.value}</span>", unsafe_allow_html=True)

    st.info(result.summary)

    # 标准来源显示
    source_badges = {
        "permit": "🔑 排污许可证",
        "local": "📍 地方标准",
        "national": "🏛️ 国家标准",
    }
    source_label = source_badges.get(
        getattr(result, "standard_source", None) or "national",
        "🏛️ 国家标准"
    )
    st.markdown(f"**执行标准**：{result.standard_name}（{result.standard_grade}）　来源：{source_label}")

    # 整改方案（如有）
    remediation = getattr(result, "remediation_plan", None)
    if remediation:
        with st.expander("📋 分级整改方案", expanded=True):
            st.markdown(remediation)

    st.markdown("### 逐项诊断明细")
    for i, r in enumerate(result.pollutant_results):
        display_pollutant_result(r, i, use_ai)

    # 报告下载区
    st.divider()
    st.markdown('<div class="report-download-area">', unsafe_allow_html=True)
    st.subheader("合规诊断报告")
    if result.report_markdown:
        with st.expander("展开查看完整报告", expanded=False):
            st.markdown(result.report_markdown)

        col_dl1, col_dl2 = st.columns(2)
        with col_dl1:
            st.download_button(
                label="下载报告 (Markdown)",
                data=result.report_markdown,
                file_name=f"合规诊断报告_{result.enterprise_name}.md",
                mime="text/markdown",
                use_container_width=True,
            )
        with col_dl2:
            try:
                from backend.app.services.pdf_service import markdown_to_pdf_bytes
                pdf_bytes = markdown_to_pdf_bytes(
                    result.report_markdown,
                    title=f"废水排放合规诊断报告 — {result.enterprise_name}",
                )
                st.download_button(
                    label="下载报告 (PDF)",
                    data=pdf_bytes,
                    file_name=f"合规诊断报告_{result.enterprise_name}.pdf",
                    mime="application/pdf",
                    use_container_width=True,
                )
            except Exception as e:
                st.caption(f"PDF 导出需要安装 fpdf2: pip install fpdf2")
    st.markdown('</div>', unsafe_allow_html=True)


def render_sidebar():
    with st.sidebar:
        # ---- 品牌区 ----
        st.markdown("""
        <div style="padding: 1rem 0 0.5rem 0; margin-bottom: 0.5rem;">
            <div style="font-size: 1.6rem; font-weight: 800; letter-spacing: 1px;
                        background: linear-gradient(135deg, #22d3ee, #14b8a6);
                        -webkit-background-clip: text; -webkit-text-fill-color: transparent;">
                排放智查
            </div>
            <div style="font-size: 0.78rem; color: rgba(148,180,210,0.65); margin-top: 2px;
                        letter-spacing: 0.5px;">
                废水合规智能诊断系统
            </div>
        </div>
        """, unsafe_allow_html=True)

        # ---- 系统状态 ----
        st.markdown('<div class="sidebar-section-title">系统状态</div>', unsafe_allow_html=True)
        std_count, doc_count = get_rag_status()
        llm_ok = llm_service.is_llm_available()

        # 获取地方标准和许可证数量
        local_count = 0
        permit_count = 0
        try:
            from validators.local_standards import list_local_standards
            local_count = len(list_local_standards())
        except Exception:
            pass
        try:
            from validators.permit_manager import list_permits
            permit_count = len(list_permits())
        except Exception:
            pass

        std_icon = "●" if std_count > 0 else "○"
        doc_icon = "●" if doc_count > 0 else "○"
        llm_icon = "●" if llm_ok else "○"
        local_icon = "●" if local_count > 0 else "○"
        permit_icon = "●" if permit_count > 0 else "○"
        std_color = "#10b981" if std_count > 0 else "#f59e0b"
        doc_color = "#10b981" if doc_count > 0 else "#6b7280"
        llm_color = "#10b981" if llm_ok else "#f59e0b"
        local_color = "#10b981" if local_count > 0 else "#6b7280"
        permit_color = "#10b981" if permit_count > 0 else "#6b7280"
        std_text = f"{std_count} 条" if std_count > 0 else "未构建"
        doc_text = f"{doc_count} 条" if doc_count > 0 else "空"
        llm_text = llm_service.LLM_MODEL if llm_ok else "未配置"
        local_text = f"{local_count} 省" if local_count > 0 else "无"
        permit_text = f"{permit_count} 家" if permit_count > 0 else "无"

        st.markdown(f"""
        <div class="sidebar-status-card">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;">
                <span>国标索引</span>
                <span class="status-indicator" style="color:{std_color};">{std_icon} {std_text}</span>
            </div>
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;">
                <span>地方标准</span>
                <span class="status-indicator" style="color:{local_color};">{local_icon} {local_text}</span>
            </div>
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;">
                <span>排污许可证</span>
                <span class="status-indicator" style="color:{permit_color};">{permit_icon} {permit_text}</span>
            </div>
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;">
                <span>文档索引</span>
                <span class="status-indicator" style="color:{doc_color};">{doc_icon} {doc_text}</span>
            </div>
            <div style="display:flex; justify-content:space-between; align-items:center;">
                <span>LLM 模型</span>
                <span class="status-indicator" style="color:{llm_color};">{llm_icon} {llm_text}</span>
            </div>
        </div>
        """, unsafe_allow_html=True)

        st.markdown('<div class="sidebar-divider"></div>', unsafe_allow_html=True)

        # ---- 功能导航 ----
        st.markdown('<div class="sidebar-section-title">功能导航</div>', unsafe_allow_html=True)
        page = st.radio(
            "功能导航",
            ["合规诊断", "批量导入", "诊断历史", "示例演示", "知识库管理", "RAG检索调试", "系统配置", "关于系统"],
            index=0,
            label_visibility="collapsed",
        )

        st.markdown('<div class="sidebar-divider"></div>', unsafe_allow_html=True)

        # ---- 支持标准（折叠） ----
        st.markdown('<div class="sidebar-section-title">支持标准</div>', unsafe_allow_html=True)
        with st.expander(f"查看全部标准（{std_count} 条国标 + {local_count} 省地方标准）", expanded=False):
            standards_list = [
                "GB 8978-1996 污水综合排放标准",
                "GB 18918-2002 城镇污水处理厂",
                "GB 31571-2015 石油化学工业",
                "GB 31572-2015 合成树脂工业",
                "GB 4287-2012 纺织染整工业",
                "GB 3544-2008 制浆造纸工业",
                "GB 21900-2008 电镀行业",
                "GB 21903-2008 发酵类制药",
                "GB 13458-2013 合成氨工业",
                "GB 15580-2011 磷肥工业",
                "GB 13456-2012 钢铁工业",
                "GB 20426-2006 煤炭工业",
                "GB 19821-2005 啤酒工业",
                "GB 13457-1992 肉类加工",
                "GB 25463-2010 油墨工业",
                "GB 19431-2004 味精工业",
                "GB 27631-2011 发酵酒精/白酒",
                "HJ 473-2009 乳制品工业",
            ]
            for s in standards_list:
                st.caption(f"- {s}")

            # 显示地方标准
            if local_count > 0:
                st.markdown("**地方标准：**")
                try:
                    for ls in list_local_standards():
                        province = ls.get("province", "?")
                        std_id = ls.get("standard_id", "?")
                        st.caption(f"- [{province}] {std_id}")
                except Exception:
                    pass

            # 显示排污许可证
            if permit_count > 0:
                st.markdown("**排污许可证：**")
                try:
                    for p in list_permits():
                        name = p.get("enterprise_name", "?")
                        st.caption(f"- {name}")
                except Exception:
                    pass

        st.markdown('<div class="sidebar-divider"></div>', unsafe_allow_html=True)
        st.markdown("""
        <div style="text-align:center; padding: 0.5rem 0;">
            <span style="font-size: 0.72rem; color: rgba(148,180,210,0.45); letter-spacing: 0.5px;">
                v3.0 模块化 · 排放智查
            </span>
        </div>
        """, unsafe_allow_html=True)

    return page

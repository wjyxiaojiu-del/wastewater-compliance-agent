"""诊断历史记录页面（含对比功能）"""
import json
import streamlit as st
from backend.app.services import history_service
from frontend.components.shared import display_result


def _load_result_from_detail(record_id: str):
    """从历史记录中加载完整 DiagnosisResult"""
    detail = history_service.get_history_detail(record_id)
    if detail and detail.get("result_json"):
        from backend.app.models.data_models import DiagnosisResult
        return DiagnosisResult(**json.loads(detail["result_json"]))
    return None


def _render_compare(records_to_compare: list[dict]):
    """并排对比 2~4 条诊断记录"""
    if len(records_to_compare) < 2:
        st.warning("请至少选择 2 条记录进行对比。")
        return

    st.subheader(f"对比分析（{len(records_to_compare)} 条记录）")

    # 加载完整结果
    results = []
    for rec in records_to_compare:
        r = _load_result_from_detail(rec["id"])
        if r:
            results.append(r)

    if len(results) < 2:
        st.error("部分记录加载失败。")
        return

    # ---- 总览对比表 ----
    st.markdown("### 总览对比")
    overview = []
    for r in results:
        overview.append({
            "企业": r.enterprise_name,
            "行业": r.industry,
            "标准": r.standard_name,
            "等级": r.standard_grade,
            "综合风险": r.overall_risk.value,
            "达标": r.compliance_count,
            "临界": r.warning_count,
            "超标": r.exceed_count,
        })
    st.dataframe(overview, use_container_width=True)

    # ---- 逐指标对比 ----
    st.markdown("### 逐指标对比")

    # 收集所有出现过的污染物
    all_pollutant_names = []
    seen = set()
    for r in results:
        for p in r.pollutant_results:
            if p.name not in seen:
                seen.add(p.name)
                all_pollutant_names.append(p.name)

    # 构建对比表格
    compare_rows = []
    for pname in all_pollutant_names:
        row = {"污染物": pname}
        for r in results:
            label = r.enterprise_name[:8]
            for p in r.pollutant_results:
                if p.name == pname:
                    row[f"{label}_检测值"] = f"{p.detected_value}{p.unit}"
                    row[f"{label}_限值"] = p.limit_value
                    row[f"{label}_判定"] = p.risk_level.value
                    if p.exceed_ratio > 0:
                        row[f"{label}_超标倍数"] = f"{p.exceed_ratio:.2f}"
                    break
                else:
                    row[f"{label}_检测值"] = "-"
                    row[f"{label}_限值"] = "-"
                    row[f"{label}_判定"] = "-"
        compare_rows.append(row)

    st.dataframe(compare_rows, use_container_width=True)

    # ---- 柱状图对比 ----
    st.markdown("### 检测值对比图")
    import pandas as pd

    chart_data = {}
    for r in results:
        label = r.enterprise_name[:10]
        for p in r.pollutant_results:
            if p.name not in chart_data:
                chart_data[p.name] = {}
            chart_data[p.name][label] = p.detected_value

    if chart_data:
        df = pd.DataFrame(chart_data).T
        st.bar_chart(df)

    # ---- 风险变化分析 ----
    if len(results) == 2:
        st.markdown("### 风险变化分析")
        r1, r2 = results[0], results[1]

        improved = []
        worsened = []
        unchanged = []

        names1 = {p.name: p for p in r1.pollutant_results}
        names2 = {p.name: p for p in r2.pollutant_results}

        risk_order = {"达标": 0, "临界风险": 1, "轻度超标": 2, "中度超标": 3, "严重超标": 4}

        for name in set(list(names1.keys()) + list(names2.keys())):
            p1 = names1.get(name)
            p2 = names2.get(name)
            if p1 and p2:
                r1_level = risk_order.get(p1.risk_level.value, 0)
                r2_level = risk_order.get(p2.risk_level.value, 0)
                if r2_level < r1_level:
                    improved.append(f"{p1.full_name}: {p1.risk_level.value} → {p2.risk_level.value}")
                elif r2_level > r1_level:
                    worsened.append(f"{p1.full_name}: {p1.risk_level.value} → {p2.risk_level.value}")
                else:
                    unchanged.append(p1.full_name)

        col1, col2, col3 = st.columns(3)
        with col1:
            st.success(f"改善 ({len(improved)})")
            for item in improved:
                st.caption(item)
        with col2:
            st.error(f"恶化 ({len(worsened)})")
            for item in worsened:
                st.caption(item)
        with col3:
            st.info(f"不变 ({len(unchanged)})")
            for item in unchanged:
                st.caption(item)


def render():
    st.markdown("""
    <div class="hero-banner fade-in-up">
        <h1 style="margin:0; font-size:1.8rem;">诊断历史记录</h1>
        <p style="margin:0.4rem 0 0 0; opacity:0.85; font-size:0.95rem;">
            查看、回溯、对比历次合规诊断结果
        </p>
    </div>
    """, unsafe_allow_html=True)

    tab_list, tab_compare, tab_stats = st.tabs(["历史列表", "诊断对比", "统计概览"])

    # =========================================================
    # Tab 1: 历史列表
    # =========================================================
    with tab_list:
        records = history_service.get_history(limit=100)

        if not records:
            st.info("暂无诊断记录。进行一次合规诊断后，结果将自动保存到历史中。")
            return

        col_f1, col_f2 = st.columns(2)
        with col_f1:
            risk_filter = st.selectbox(
                "按风险等级筛选",
                ["全部", "极高风险", "高风险", "中等风险", "低风险"],
                index=0,
            )
        with col_f2:
            keyword = st.text_input("搜索企业名称", "")

        filtered = records
        if risk_filter != "全部":
            filtered = [r for r in filtered if r.get("overall_risk") == risk_filter]
        if keyword.strip():
            kw = keyword.strip()
            filtered = [r for r in filtered if kw in r.get("enterprise_name", "")]

        st.markdown(f"共 **{len(filtered)}** 条记录")

        for rec in filtered:
            risk = rec.get("overall_risk", "未知")
            risk_classes = {
                "低风险": "risk-low", "中等风险": "risk-medium",
                "高风险": "risk-high", "极高风险": "risk-critical",
            }
            risk_cls = risk_classes.get(risk, "")
            badge_cls = risk_cls if risk_cls else ""

            record_id = rec.get("id", "")
            st.markdown(f"""
            <div class="history-card {risk_cls} fade-in-up">
                <div style="display:flex; justify-content:space-between; align-items:center;">
                    <div>
                        <strong style="font-size:1.05rem;">{rec.get('enterprise_name', '-')}</strong>
                        <span class="risk-badge {badge_cls}" style="margin-left:8px;">{risk}</span>
                    </div>
                    <span style="font-size:0.78rem; color:var(--wa-text-secondary);">
                        {rec.get('timestamp', '')}
                    </span>
                </div>
                <div style="margin-top:6px; font-size:0.82rem; color:var(--wa-text-secondary);">
                    {rec.get('industry', '-')} · {rec.get('province', '-')} ·
                    {rec.get('standard_name', '-')}（{rec.get('standard_grade', '-')}）
                    &nbsp;|&nbsp; 达标 {rec.get('compliance_count', 0)} ·
                    超标 {rec.get('exceed_count', 0)} ·
                    临界 {rec.get('warning_count', 0)}
                </div>
            </div>
            """, unsafe_allow_html=True)

            col_btn1, col_btn2, _, _ = st.columns([1, 1, 4, 2])
            with col_btn1:
                if st.button("查看", key=f"view_{record_id}", use_container_width=True):
                    st.session_state[f"show_detail_{record_id}"] = True
                    st.rerun()
            with col_btn2:
                if st.button("删除", key=f"del_{record_id}", use_container_width=True):
                    history_service.delete_history(record_id)
                    st.rerun()

            if st.session_state.get(f"show_detail_{record_id}"):
                result = _load_result_from_detail(record_id)
                if result:
                    display_result(result, use_ai=True)
                if st.button("收起", key=f"hide_{record_id}"):
                    del st.session_state[f"show_detail_{record_id}"]
                    st.rerun()

        if filtered and st.button("清空所有历史记录", type="secondary"):
            history_service.clear_history()
            st.success("历史记录已清空。")
            st.rerun()

    # =========================================================
    # Tab 2: 诊断对比
    # =========================================================
    with tab_compare:
        records = history_service.get_history(limit=100)

        if len(records) < 2:
            st.info("至少需要 2 条诊断记录才能进行对比。请先进行多次诊断。")
            return

        st.markdown("选择要对比的记录（2~4 条）：")

        # 多选
        options = []
        for rec in records:
            label = (
                f"{rec['enterprise_name']} — {rec.get('overall_risk', '?')} — "
                f"{rec.get('timestamp', '')}"
            )
            options.append({"label": label, "id": rec["id"], "data": rec})

        selected_indices = []
        for i, opt in enumerate(options):
            if st.checkbox(opt["label"], key=f"cmp_{opt['id']}"):
                selected_indices.append(i)

        if selected_indices:
            selected_records = [options[i]["data"] for i in selected_indices[:4]]

            if len(selected_indices) > 4:
                st.warning("最多选择 4 条记录进行对比。")

            if st.button("开始对比", type="primary", use_container_width=True):
                _render_compare(selected_records)

        # 快速对比：同一企业不同时间
        st.divider()
        st.markdown("### 快速对比（同企业历史）")

        enterprise_names = list({r["enterprise_name"] for r in records})
        selected_ent = st.selectbox("选择企业", [""] + enterprise_names, key="cmp_ent")

        if selected_ent:
            ent_records = [r for r in records if r["enterprise_name"] == selected_ent]
            if len(ent_records) >= 2:
                st.caption(f"该企业共有 {len(ent_records)} 条记录")
                if st.button("对比最近两条", key="cmp_recent"):
                    _render_compare(ent_records[:2])
            else:
                st.info("该企业只有 1 条记录，无法对比。")

    # =========================================================
    # Tab 3: 统计概览
    # =========================================================
    with tab_stats:
        records = history_service.get_history(limit=200)
        if not records:
            st.info("暂无数据。")
            return

        st.subheader("诊断统计概览")

        total = len(records)
        risk_counts = {}
        industry_counts = {}
        for r in records:
            risk = r.get("overall_risk", "未知")
            risk_counts[risk] = risk_counts.get(risk, 0) + 1
            ind = r.get("industry", "未知")
            industry_counts[ind] = industry_counts.get(ind, 0) + 1

        col1, col2, col3, col4 = st.columns(4)
        col1.metric("总诊断次数", total)
        col2.metric("低风险", risk_counts.get("低风险", 0))
        col3.metric("中等风险", risk_counts.get("中等风险", 0))
        col4.metric("高/极高风险",
                     risk_counts.get("高风险", 0) + risk_counts.get("极高风险", 0))

        st.divider()

        import pandas as pd

        st.markdown("**风险等级分布**")
        df_risk = pd.DataFrame([
            {"风险等级": k, "次数": v} for k, v in risk_counts.items()
        ])
        st.bar_chart(df_risk.set_index("风险等级"))

        st.markdown("**行业分布**")
        df_ind = pd.DataFrame([
            {"行业": k, "次数": v} for k, v in
            sorted(industry_counts.items(), key=lambda x: -x[1])
        ])
        st.bar_chart(df_ind.set_index("行业"))

        # 趋势分析
        st.divider()
        st.markdown("**超标指标 TOP 5**")
        pollutant_exceed = {}
        for r in records:
            if r.get("result_json"):
                try:
                    data = json.loads(r["result_json"])
                    for p in data.get("pollutant_results", []):
                        if p.get("risk_level") not in ("达标", "临界风险"):
                            name = p.get("full_name", p.get("name", "?"))
                            pollutant_exceed[name] = pollutant_exceed.get(name, 0) + 1
                except Exception:
                    pass

        if pollutant_exceed:
            top5 = sorted(pollutant_exceed.items(), key=lambda x: -x[1])[:5]
            df_top = pd.DataFrame([
                {"污染物": k, "超标次数": v} for k, v in top5
            ])
            st.bar_chart(df_top.set_index("污染物"))
        else:
            st.info("暂无超标数据。")

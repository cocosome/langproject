import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import plotly.io as pio
from datetime import date

# ── 페이지 설정 ───────────────────────────────────────────────────────
st.set_page_config(
    page_title="영업 CRM 대시보드",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
[data-testid="metric-container"] {
    background-color: white;
    border: 1px solid #e0e0e0;
    border-radius: 10px;
    padding: 16px 20px;
    box-shadow: 0 1px 4px rgba(0,0,0,0.07);
}
[data-testid="metric-container"] [data-testid="stMetricLabel"] {
    font-size: 13px;
    color: #6C757D;
    font-weight: 500;
}
[data-testid="metric-container"] [data-testid="stMetricValue"] {
    font-size: 26px;
    font-weight: 700;
    color: #1B4F9B;
}
[data-testid="metric-container"] [data-testid="stMetricDelta"] {
    font-size: 13px;
}
.section-header {
    font-size: 17px;
    font-weight: 700;
    color: #1B4F9B;
    border-left: 4px solid #F18F01;
    padding-left: 10px;
    margin: 22px 0 10px 0;
}
.stTabs [data-baseweb="tab"] {
    font-size: 14px;
    font-weight: 600;
}
</style>
""", unsafe_allow_html=True)

# ── 컬러 팔레트 ───────────────────────────────────────────────────────
STATUS_COLORS = {"완료": "#3BB273", "진행중": "#F4A261", "취소": "#E84855"}
RESULT_COLORS = {"긍정": "#3BB273", "부정": "#E84855", "보류": "#F4A261"}
GRADE_COLORS = {"VIP": "#F18F01", "일반": "#1B4F9B", "신규": "#2E86AB"}
MAIN_PALETTE = ["#1B4F9B", "#2E86AB", "#F18F01", "#3BB273", "#E84855", "#F4A261", "#9B59B6"]

pio.templates["crm"] = go.layout.Template(
    layout=go.Layout(
        font=dict(family="Malgun Gothic, AppleGothic, sans-serif", size=12),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        colorway=MAIN_PALETTE,
        margin=dict(t=40, b=20, l=20, r=20),
    )
)
pio.templates.default = "crm"


# ── 헬퍼 함수 ────────────────────────────────────────────────────────
def fmt_krw(v):
    if v >= 1_0000_0000:
        return f"₩{v / 1_0000_0000:.1f}억"
    if v >= 1_0000:
        return f"₩{v / 1_0000:.0f}만"
    return f"₩{v:,.0f}"


def section(title):
    st.markdown(f'<div class="section-header">{title}</div>', unsafe_allow_html=True)


def yoy_delta(df, value_col, date_col):
    if df.empty:
        return None
    max_year = df[date_col].dt.year.max()
    cur = df[df[date_col].dt.year == max_year][value_col].sum()
    prev = df[df[date_col].dt.year == max_year - 1][value_col].sum()
    if prev == 0:
        return None
    return f"{(cur - prev) / prev * 100:+.1f}% (전년 대비)"


# ── 데이터 로딩 ───────────────────────────────────────────────────────
@st.cache_data
def load_data():
    base = "샘플데이터/"
    sales = pd.read_csv(base + "sales_data.csv", parse_dates=["수주일", "납품일"])
    customers = pd.read_csv(base + "customer_data.csv", parse_dates=["첫거래일"])
    activities = pd.read_csv(base + "activity_data.csv", parse_dates=["활동일"])

    # activity에 지역/거래처유형 보강
    activities = activities.merge(
        customers[["거래처명", "지역", "거래처유형"]], on="거래처명", how="left"
    )

    # 월 컬럼 추가
    sales["연월"] = sales["수주일"].dt.to_period("M").astype(str)

    return sales, customers, activities


sales_raw, customers_raw, activities_raw = load_data()

# ── 사이드바 필터 ─────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 📊 영업 CRM 대시보드")
    st.markdown("---")
    st.markdown("### 필터")

    min_date = sales_raw["수주일"].min().date()
    max_date = sales_raw["수주일"].max().date()
    date_range = st.date_input(
        "수주일 범위",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date,
    )

    all_regions = sorted(sales_raw["지역"].dropna().unique().tolist())
    regions = st.multiselect("지역", all_regions, default=all_regions)

    all_managers = sorted(sales_raw["담당영업"].dropna().unique().tolist())
    managers = st.multiselect("담당영업", all_managers, default=all_managers)

    all_types = sorted(sales_raw["거래처유형"].dropna().unique().tolist())
    cust_types = st.multiselect("거래처유형", all_types, default=all_types)

    all_grades = sorted(customers_raw["등급"].dropna().unique().tolist())
    grades = st.multiselect("거래처 등급", all_grades, default=all_grades)

    st.markdown("---")
    st.caption("데이터 기준: 샘플데이터 CSV")

# ── 필터 적용 ─────────────────────────────────────────────────────────
if len(date_range) == 2:
    d_start, d_end = pd.Timestamp(date_range[0]), pd.Timestamp(date_range[1])
else:
    d_start, d_end = sales_raw["수주일"].min(), sales_raw["수주일"].max()

sales_f = sales_raw[
    sales_raw["수주일"].between(d_start, d_end)
    & sales_raw["지역"].isin(regions)
    & sales_raw["담당영업"].isin(managers)
    & sales_raw["거래처유형"].isin(cust_types)
].copy()

customers_f = customers_raw[
    customers_raw["지역"].isin(regions)
    & customers_raw["거래처유형"].isin(cust_types)
    & customers_raw["등급"].isin(grades)
].copy()

activities_f = activities_raw[
    activities_raw["활동일"].between(d_start, d_end)
    & activities_raw["담당영업"].isin(managers)
    & activities_raw["지역"].isin(regions)
    & activities_raw["거래처유형"].isin(cust_types)
].copy()

# ── 탭 ───────────────────────────────────────────────────────────────
tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
    "📊 영업 현황",
    "🔄 파이프라인",
    "🏢 거래처 분석",
    "📦 제품 분석",
    "👤 영업사원 성과",
    "📋 활동 현황",
])


# ══════════════════════════════════════════════════════════════════════
# TAB 1 — 영업 현황
# ══════════════════════════════════════════════════════════════════════
with tab1:
    st.markdown("## 영업 현황 Overview")

    completed = sales_f[sales_f["수주상태"] == "완료"]
    total_sales = completed["매출금액"].sum()
    total_orders = sales_f["수주금액"].sum()
    total_receivable = sales_f["미수금"].sum()
    total_count = len(sales_f)

    section("핵심 지표")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("총 매출금액", fmt_krw(total_sales), yoy_delta(completed, "매출금액", "수주일"))
    c2.metric("총 수주금액", fmt_krw(total_orders), yoy_delta(sales_f, "수주금액", "수주일"))
    c3.metric("미수금 합계", fmt_krw(total_receivable))
    c4.metric("거래 건수", f"{total_count:,}건")

    section("분기별 매출 추이")
    if not sales_f.empty:
        quarter_sales = (
            completed.groupby(["분기", "제품군"])["매출금액"]
            .sum()
            .reset_index()
        )
        quarter_sales = quarter_sales[quarter_sales["분기"].notna()]
        quarter_order = sorted(quarter_sales["분기"].unique())
        fig_trend = px.line(
            quarter_sales,
            x="분기",
            y="매출금액",
            color="제품군",
            markers=True,
            category_orders={"분기": quarter_order},
            labels={"매출금액": "매출금액 (원)", "분기": "분기"},
        )
        fig_trend.update_yaxes(tickformat=",")
        fig_trend.update_layout(height=360, legend_title="제품군")
        st.plotly_chart(fig_trend, use_container_width=True)

    section("월별 수주 vs 매출 & 수주상태 분포")
    col_left, col_right = st.columns([2, 1])

    with col_left:
        monthly = (
            sales_f.groupby("연월")
            .agg(수주금액=("수주금액", "sum"), 매출금액=("매출금액", "sum"))
            .reset_index()
            .sort_values("연월")
        )
        fig_combo = go.Figure()
        fig_combo.add_trace(go.Bar(x=monthly["연월"], y=monthly["수주금액"], name="수주금액", marker_color="#1B4F9B", opacity=0.8))
        fig_combo.add_trace(go.Scatter(x=monthly["연월"], y=monthly["매출금액"], name="매출금액", mode="lines+markers", line=dict(color="#F18F01", width=2)))
        fig_combo.update_layout(height=300, legend=dict(orientation="h", y=1.1), yaxis_tickformat=",")
        st.plotly_chart(fig_combo, use_container_width=True)

    with col_right:
        status_cnt = sales_f["수주상태"].value_counts().reset_index()
        status_cnt.columns = ["수주상태", "건수"]
        fig_donut = px.pie(
            status_cnt,
            names="수주상태",
            values="건수",
            hole=0.45,
            color="수주상태",
            color_discrete_map=STATUS_COLORS,
        )
        fig_donut.update_layout(height=300, showlegend=True, legend=dict(orientation="h", y=-0.1))
        fig_donut.update_traces(textinfo="label+percent")
        st.plotly_chart(fig_donut, use_container_width=True)


# ══════════════════════════════════════════════════════════════════════
# TAB 2 — 파이프라인
# ══════════════════════════════════════════════════════════════════════
with tab2:
    st.markdown("## 영업 파이프라인")

    in_progress = sales_f[sales_f["수주상태"] == "진행중"]
    done = sales_f[sales_f["수주상태"] == "완료"]
    completion_rate = len(done) / (len(done) + len(in_progress)) * 100 if (len(done) + len(in_progress)) > 0 else 0

    section("파이프라인 지표")
    c1, c2, c3 = st.columns(3)
    c1.metric("진행중 건수", f"{len(in_progress):,}건")
    c2.metric("진행중 수주금액", fmt_krw(in_progress["수주금액"].sum()))
    c3.metric("완료율", f"{completion_rate:.1f}%")

    section("파이프라인 퍼널 & 담당자별 현황")
    col_left, col_right = st.columns([1, 2])

    with col_left:
        funnel_data = pd.DataFrame({
            "단계": ["전체 수주", "납품 완료", "매출 인식"],
            "건수": [
                len(sales_f),
                len(sales_f[sales_f["납품일"].notna()]),
                len(done),
            ]
        })
        fig_funnel = go.Figure(go.Funnel(
            y=funnel_data["단계"],
            x=funnel_data["건수"],
            textinfo="value+percent initial",
            marker=dict(color=["#1B4F9B", "#2E86AB", "#3BB273"]),
        ))
        fig_funnel.update_layout(height=320)
        st.plotly_chart(fig_funnel, use_container_width=True)

    with col_right:
        mgr_status = (
            sales_f.groupby(["담당영업", "수주상태"])["수주금액"]
            .sum()
            .reset_index()
        )
        fig_stacked = px.bar(
            mgr_status,
            x="담당영업",
            y="수주금액",
            color="수주상태",
            barmode="stack",
            color_discrete_map=STATUS_COLORS,
            labels={"수주금액": "수주금액 (원)"},
        )
        fig_stacked.update_yaxes(tickformat=",")
        fig_stacked.update_layout(height=320, legend_title="수주상태")
        st.plotly_chart(fig_stacked, use_container_width=True)

    section("진행중 거래 목록")
    if not in_progress.empty:
        cols_show = ["거래처명", "담당영업", "제품군", "제품명", "수주금액", "수주일", "납품일", "수주상태"]
        df_show = in_progress[cols_show].copy()
        df_show["수주금액"] = df_show["수주금액"].map(lambda x: f"{x:,.0f}")
        st.dataframe(df_show.reset_index(drop=True), use_container_width=True, height=300)
    else:
        st.info("진행중인 거래가 없습니다.")


# ══════════════════════════════════════════════════════════════════════
# TAB 3 — 거래처 분석
# ══════════════════════════════════════════════════════════════════════
with tab3:
    st.markdown("## 거래처 분석")

    section("거래처 지표")
    c1, c2, c3 = st.columns(3)
    c1.metric("총 거래처 수", f"{len(customers_f):,}개")
    c2.metric("VIP 거래처", f"{(customers_f['등급'] == 'VIP').sum():,}개")
    c3.metric("평균 누적매출", fmt_krw(customers_f["누적매출"].mean() if not customers_f.empty else 0))

    section("유형별 매출 & 지역별 매출")
    col_left, col_right = st.columns(2)

    with col_left:
        type_sales = sales_f.groupby("거래처유형")["매출금액"].sum().reset_index()
        fig_pie = px.pie(
            type_sales,
            names="거래처유형",
            values="매출금액",
            hole=0.35,
            color_discrete_sequence=MAIN_PALETTE,
        )
        fig_pie.update_traces(textinfo="label+percent")
        fig_pie.update_layout(height=320, title="거래처유형별 매출")
        st.plotly_chart(fig_pie, use_container_width=True)

    with col_right:
        region_sales = (
            sales_f.groupby("지역")["매출금액"].sum()
            .reset_index()
            .sort_values("매출금액")
        )
        fig_region = px.bar(
            region_sales,
            x="매출금액",
            y="지역",
            orientation="h",
            color="매출금액",
            color_continuous_scale=["#D6E4F7", "#1B4F9B"],
            labels={"매출금액": "매출금액 (원)"},
        )
        fig_region.update_xaxes(tickformat=",")
        fig_region.update_layout(height=320, title="지역별 매출", coloraxis_showscale=False)
        st.plotly_chart(fig_region, use_container_width=True)

    section("등급별 거래처 분포 & 누적매출 분포")
    col_left, col_right = st.columns(2)

    with col_left:
        grade_dist = customers_f.groupby(["거래처유형", "등급"]).size().reset_index(name="건수")
        fig_grade = px.bar(
            grade_dist,
            x="거래처유형",
            y="건수",
            color="등급",
            barmode="group",
            color_discrete_map=GRADE_COLORS,
        )
        fig_grade.update_layout(height=300, title="유형별 등급 분포")
        st.plotly_chart(fig_grade, use_container_width=True)

    with col_right:
        fig_hist = px.histogram(
            customers_f,
            x="누적매출",
            nbins=15,
            color_discrete_sequence=["#2E86AB"],
            labels={"누적매출": "누적매출 (원)", "count": "거래처 수"},
        )
        fig_hist.update_xaxes(tickformat=",")
        fig_hist.update_layout(height=300, title="누적매출 분포")
        st.plotly_chart(fig_hist, use_container_width=True)

    section("거래처 목록")
    cust_show = customers_f[["거래처명", "거래처유형", "지역", "등급", "담당자명", "첫거래일", "누적매출"]].copy()
    cust_show["누적매출"] = cust_show["누적매출"].map(lambda x: f"{x:,.0f}")
    cust_show["첫거래일"] = cust_show["첫거래일"].dt.strftime("%Y-%m-%d")
    st.dataframe(cust_show.reset_index(drop=True), use_container_width=True, height=300)


# ══════════════════════════════════════════════════════════════════════
# TAB 4 — 제품 분석
# ══════════════════════════════════════════════════════════════════════
with tab4:
    st.markdown("## 제품 분석")

    completed_prod = sales_f[sales_f["수주상태"] == "완료"]
    top_cat = (
        completed_prod.groupby("제품군")["매출금액"].sum().idxmax()
        if not completed_prod.empty else "-"
    )

    section("제품 지표")
    c1, c2, c3 = st.columns(3)
    c1.metric("제품군 수", f"{sales_f['제품군'].nunique()}개")
    c2.metric("최다 매출 제품군", top_cat)
    c3.metric("평균 수주금액", fmt_krw(sales_f["수주금액"].mean() if not sales_f.empty else 0))

    section("제품군 트리맵 & 분기별 추이")
    col_left, col_right = st.columns(2)

    with col_left:
        tree_data = completed_prod.groupby(["제품군", "제품명"])["매출금액"].sum().reset_index()
        if not tree_data.empty:
            fig_tree = px.treemap(
                tree_data,
                path=["제품군", "제품명"],
                values="매출금액",
                color="제품군",
                color_discrete_sequence=MAIN_PALETTE,
            )
            fig_tree.update_layout(height=380, title="제품군 → 제품명 매출 트리맵")
            st.plotly_chart(fig_tree, use_container_width=True)

    with col_right:
        prod_quarter = (
            completed_prod.groupby(["분기", "제품군"])["매출금액"]
            .sum()
            .reset_index()
        )
        quarter_order = sorted(prod_quarter["분기"].dropna().unique())
        fig_pq = px.line(
            prod_quarter,
            x="분기",
            y="매출금액",
            color="제품군",
            markers=True,
            category_orders={"분기": quarter_order},
            labels={"매출금액": "매출금액 (원)"},
        )
        fig_pq.update_yaxes(tickformat=",")
        fig_pq.update_layout(height=380, title="제품군별 분기 추이")
        st.plotly_chart(fig_pq, use_container_width=True)

    section("제품명별 수주 vs 매출")
    prod_compare = (
        sales_f.groupby("제품명")
        .agg(수주금액=("수주금액", "sum"), 매출금액=("매출금액", "sum"))
        .reset_index()
        .sort_values("수주금액", ascending=False)
    )
    fig_prod = px.bar(
        prod_compare.melt(id_vars="제품명", var_name="구분", value_name="금액"),
        x="제품명",
        y="금액",
        color="구분",
        barmode="group",
        color_discrete_sequence=["#1B4F9B", "#F18F01"],
    )
    fig_prod.update_yaxes(tickformat=",")
    fig_prod.update_layout(height=320)
    st.plotly_chart(fig_prod, use_container_width=True)

    section("제품군별 미수금률")
    receivable_rate = (
        sales_f.groupby("제품군")
        .apply(lambda d: d["미수금"].sum() / d["수주금액"].sum() * 100 if d["수주금액"].sum() > 0 else 0)
        .reset_index(name="미수금률(%)")
        .sort_values("미수금률(%)", ascending=False)
    )
    fig_recv = px.bar(
        receivable_rate,
        x="제품군",
        y="미수금률(%)",
        color="미수금률(%)",
        color_continuous_scale=["#D6E4F7", "#E84855"],
        labels={"미수금률(%)": "미수금률 (%)"},
    )
    fig_recv.update_layout(height=280, coloraxis_showscale=False)
    st.plotly_chart(fig_recv, use_container_width=True)


# ══════════════════════════════════════════════════════════════════════
# TAB 5 — 영업사원 성과
# ══════════════════════════════════════════════════════════════════════
with tab5:
    st.markdown("## 영업사원 성과")

    # 영업사원별 집계
    mgr_agg = (
        sales_f.groupby("담당영업")
        .agg(
            매출금액=("매출금액", "sum"),
            수주금액=("수주금액", "sum"),
            수주건수=("거래ID", "count"),
            완료건수=("수주상태", lambda x: (x == "완료").sum()),
            평균수주금액=("수주금액", "mean"),
        )
        .reset_index()
    )
    mgr_agg["완료율(%)"] = (mgr_agg["완료건수"] / mgr_agg["수주건수"] * 100).round(1)

    act_cnt = activities_f.groupby("담당영업").size().reset_index(name="활동건수")
    mgr_agg = mgr_agg.merge(act_cnt, on="담당영업", how="left").fillna(0)

    section("영업사원별 비교 레이더 차트")
    if not mgr_agg.empty:
        axes = ["매출금액", "수주건수", "완료율(%)", "평균수주금액", "활동건수"]
        normalized = mgr_agg.copy()
        for ax in axes:
            mx = normalized[ax].max()
            normalized[ax] = normalized[ax] / mx if mx > 0 else 0

        fig_radar = go.Figure()
        colors_radar = MAIN_PALETTE
        for i, row in normalized.iterrows():
            fig_radar.add_trace(go.Scatterpolar(
                r=[row[ax] for ax in axes] + [row[axes[0]]],
                theta=axes + [axes[0]],
                fill="toself",
                name=row["담당영업"],
                line=dict(color=colors_radar[i % len(colors_radar)]),
                opacity=0.6,
            ))
        fig_radar.update_layout(
            polar=dict(radialaxis=dict(visible=True, range=[0, 1])),
            height=420,
            showlegend=True,
        )
        st.plotly_chart(fig_radar, use_container_width=True)

    section("분기별 매출 히트맵 & 완료율")
    col_left, col_right = st.columns(2)

    with col_left:
        heat_data = (
            sales_f[sales_f["수주상태"] == "완료"]
            .groupby(["담당영업", "분기"])["매출금액"]
            .sum()
            .reset_index()
        )
        if not heat_data.empty:
            pivot = heat_data.pivot(index="담당영업", columns="분기", values="매출금액").fillna(0)
            pivot = pivot.reindex(columns=sorted(pivot.columns))
            fig_heat = go.Figure(go.Heatmap(
                z=pivot.values,
                x=pivot.columns.tolist(),
                y=pivot.index.tolist(),
                colorscale=[[0, "#EBF5FB"], [1, "#1B4F9B"]],
                text=[[fmt_krw(v) for v in row] for row in pivot.values],
                texttemplate="%{text}",
                textfont=dict(size=10),
                hovertemplate="분기: %{x}<br>담당영업: %{y}<br>매출금액: %{text}<extra></extra>",
            ))
            fig_heat.update_layout(height=320, title="담당영업별 분기 매출 히트맵")
            st.plotly_chart(fig_heat, use_container_width=True)

    with col_right:
        mgr_rate = mgr_agg[["담당영업", "완료율(%)"]].sort_values("완료율(%)")
        fig_rate = px.bar(
            mgr_rate,
            x="완료율(%)",
            y="담당영업",
            orientation="h",
            color="완료율(%)",
            color_continuous_scale=["#D6E4F7", "#3BB273"],
            text="완료율(%)",
        )
        fig_rate.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
        fig_rate.update_layout(height=320, title="영업사원별 완료율", coloraxis_showscale=False)
        st.plotly_chart(fig_rate, use_container_width=True)

    section("영업사원별 제품군 매출 구성")
    mgr_prod = (
        sales_f[sales_f["수주상태"] == "완료"]
        .groupby(["담당영업", "제품군"])["매출금액"]
        .sum()
        .reset_index()
    )
    fig_mgr_prod = px.bar(
        mgr_prod,
        x="담당영업",
        y="매출금액",
        color="제품군",
        barmode="stack",
        labels={"매출금액": "매출금액 (원)"},
    )
    fig_mgr_prod.update_yaxes(tickformat=",")
    fig_mgr_prod.update_layout(height=320)
    st.plotly_chart(fig_mgr_prod, use_container_width=True)

    section("영업사원 성과 요약표")
    summary = mgr_agg[["담당영업", "수주건수", "완료건수", "완료율(%)", "매출금액", "수주금액", "평균수주금액", "활동건수"]].copy()
    for col in ["매출금액", "수주금액", "평균수주금액"]:
        summary[col] = summary[col].map(lambda x: f"{x:,.0f}")
    st.dataframe(summary.reset_index(drop=True), use_container_width=True)


# ══════════════════════════════════════════════════════════════════════
# TAB 6 — 활동 현황
# ══════════════════════════════════════════════════════════════════════
with tab6:
    st.markdown("## 활동 현황")

    total_act = len(activities_f)
    pos_rate = (activities_f["활동결과"] == "긍정").sum() / total_act * 100 if total_act > 0 else 0
    today = pd.Timestamp.today()
    this_month_act = activities_f[
        (activities_f["활동일"].dt.year == today.year) &
        (activities_f["활동일"].dt.month == today.month)
    ]
    top_type = activities_f["활동유형"].value_counts().index[0] if total_act > 0 else "-"

    section("활동 지표")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("총 활동 건수", f"{total_act:,}건")
    c2.metric("긍정 결과 비율", f"{pos_rate:.1f}%")
    c3.metric("이번 달 활동", f"{len(this_month_act):,}건")
    c4.metric("최다 활동유형", top_type)

    section("활동유형별 결과 & 활동결과 분포")
    col_left, col_right = st.columns([2, 1])

    with col_left:
        act_type = activities_f.groupby(["활동유형", "활동결과"]).size().reset_index(name="건수")
        fig_act = px.bar(
            act_type,
            x="활동유형",
            y="건수",
            color="활동결과",
            barmode="stack",
            color_discrete_map=RESULT_COLORS,
        )
        fig_act.update_layout(height=320, legend_title="활동결과")
        st.plotly_chart(fig_act, use_container_width=True)

    with col_right:
        result_cnt = activities_f["활동결과"].value_counts().reset_index()
        result_cnt.columns = ["활동결과", "건수"]
        fig_donut_act = px.pie(
            result_cnt,
            names="활동결과",
            values="건수",
            hole=0.45,
            color="활동결과",
            color_discrete_map=RESULT_COLORS,
        )
        fig_donut_act.update_traces(textinfo="label+percent")
        fig_donut_act.update_layout(height=320, showlegend=False)
        st.plotly_chart(fig_donut_act, use_container_width=True)

    section("월별 활동 추이")
    activities_f["활동월"] = activities_f["활동일"].dt.to_period("M").astype(str)
    monthly_act = (
        activities_f.groupby(["활동월", "활동유형"]).size()
        .reset_index(name="건수")
        .sort_values("활동월")
    )
    fig_monthly = px.area(
        monthly_act,
        x="활동월",
        y="건수",
        color="활동유형",
        labels={"건수": "활동 건수", "활동월": "월"},
    )
    fig_monthly.update_layout(height=300)
    st.plotly_chart(fig_monthly, use_container_width=True)

    section("영업사원별 활동 결과")
    mgr_act = (
        activities_f.groupby(["담당영업", "활동결과"]).size()
        .reset_index(name="건수")
    )
    fig_mgr_act = px.bar(
        mgr_act,
        x="담당영업",
        y="건수",
        color="활동결과",
        barmode="group",
        color_discrete_map=RESULT_COLORS,
    )
    fig_mgr_act.update_layout(height=300)
    st.plotly_chart(fig_mgr_act, use_container_width=True)

    section("최근 활동 목록 (최신 20건)")
    recent = (
        activities_f[["거래처명", "담당영업", "활동유형", "활동일", "활동결과", "다음액션"]]
        .sort_values("활동일", ascending=False)
        .head(20)
        .copy()
    )
    recent["활동일"] = recent["활동일"].dt.strftime("%Y-%m-%d")
    st.dataframe(recent.reset_index(drop=True), use_container_width=True, height=350)

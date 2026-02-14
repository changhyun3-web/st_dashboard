import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import os

# 페이지 설정
st.set_page_config(
    page_title="HoneyMoon Trend Insights",
    page_icon="🏝️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 더 세련된 커스텀 CSS (Glassmorphism + Modern UI)
st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Pretendard:wght@400;700;900&display=swap');
    
    * { font-family: 'Pretendard', sans-serif; }
    
    .main {
        background: linear-gradient(135deg, #f1f5f9 0%, #e2e8f0 100%);
    }
    
    .stMetric {
        background: rgba(255, 255, 255, 0.7);
        backdrop-filter: blur(10px);
        -webkit-backdrop-filter: blur(10px);
        padding: 25px;
        border-radius: 20px;
        border: 1px solid rgba(255, 255, 255, 0.3);
        box-shadow: 0 8px 32px 0 rgba(31, 38, 135, 0.07);
    }
    
    .stTabs [data-baseweb="tab-list"] {
        gap: 30px;
        background-color: transparent;
    }
    
    .stTabs [data-baseweb="tab"] {
        height: 60px;
        font-size: 18px;
        font-weight: 700;
        color: #64748b;
    }
    
    .stTabs [data-baseweb="tab"]:hover {
        color: #3b82f6;
    }

    .stTabs [aria-selected="true"] {
        color: #1e293b !important;
        border-bottom-color: #3b82f6 !important;
    }

    [data-testid="stSidebar"] {
        background-color: #0f172a;
        color: white;
    }
    
    .stButton>button {
        background: linear-gradient(90deg, #3b82f6 0%, #2563eb 100%);
        color: white;
        border-radius: 10px;
        border: none;
        padding: 0.5rem 2rem;
        font-weight: bold;
    }
    </style>
    """, unsafe_allow_html=True)

st.title("🏝️ 네이버 트렌드: 신혼여행 관심도 분석")
st.markdown("##### AI 기반 데이터 파이프라인 (수집-정제-EDA-시각화)")

# 사이드바: 데이터 소스 및 필터
with st.sidebar:
    st.header("⚙️ 분석 설정")
    
    # 자동 로드 로직
    sample_path = "data/sample_naver_trend.csv"
    uploaded_file = st.file_uploader("데이터 업로드 (CSV)", type=["csv"])

    data_source = None
    if uploaded_file:
        data_source = uploaded_file
    elif os.path.exists(sample_path):
        data_source = sample_path
        st.success("✅ 샘플 데이터 로드 완료")
    
    if not data_source:
        st.warning("데이터 파일이 필요합니다.")
        st.stop()

    st.divider()
    st.subheader("🛠️ 필터링")

# 데이터 로딩
@st.cache_data
def get_processed_data(source):
    df = pd.read_csv(source)
    df['date'] = pd.to_datetime(df['date']).dt.strftime('%Y-%m')
    return df.sort_values('date')

df = get_processed_data(data_source)

# 사이드바 필터 상세
with st.sidebar:
    all_ages = sorted(df['age_group'].unique())
    selected_ages = st.multiselect("연령대", all_ages, default=all_ages)
    
    all_dests = sorted(df['destination'].unique())
    selected_dests = st.multiselect("여행지", all_dests, default=all_dests)
    
    dates = sorted(df['date'].unique())
    sel_range = st.select_slider("기간", options=dates, value=(dates[0], dates[-1]))

# 분석용 인사이트 생성 함수
def build_insights(df, df_last12, pivot_last12):
    if pivot_last12.empty:
        return [], []

    ages = [c for c in pivot_last12.columns]
    dests = [i for i in pivot_last12.index]

    # 연령대별 top2
    top_info = {}
    for ag in ages:
        s = pivot_last12[ag].dropna().sort_values(ascending=False)
        if len(s) >= 2:
            top_info[ag] = {
                "top1": s.index[0], "top1v": float(s.iloc[0]),
                "top2": s.index[1], "top2v": float(s.iloc[1]),
                "gap12": float(s.iloc[0] - s.iloc[1])
            }
        elif len(s) == 1:
            top_info[ag] = {"top1": s.index[0], "top1v": float(s.iloc[0]),
                            "top2": None, "top2v": None, "gap12": None}

    # 여행지별 연령 격차(max-min)
    gap_series = (pivot_last12.max(axis=1) - pivot_last12.min(axis=1)).dropna()
    if not gap_series.empty:
        sorted_gap = gap_series.sort_values(ascending=False)
        max_gap_dest, max_gap_value = sorted_gap.index[0], float(sorted_gap.iloc[0])
        min_gap_dest, min_gap_value = sorted_gap.index[-1], float(sorted_gap.iloc[-1])
    else:
        max_gap_dest = min_gap_dest = "N/A"
        max_gap_value = min_gap_value = 0.0

    # heatmap peak (전체기간 평균 pivot)
    pivot_all = df.pivot_table(index="destination", columns="age_group", values="ratio", aggfunc="mean")
    if not pivot_all.empty:
        peak_loc = pivot_all.stack().idxmax()
        dest_peak, age_peak = peak_loc[0], peak_loc[1]
        peak_value = float(pivot_all.loc[dest_peak, age_peak])
        
        # 공통 관심지
        overall_mean = pivot_all.mean(axis=1)
        common_dest = overall_mean.idxmax()
        common_range = f"{pivot_all.loc[common_dest].min():.1f}~{pivot_all.loc[common_dest].max():.1f}"
    else:
        dest_peak = age_peak = common_dest = "N/A"
        peak_value = 0.0
        common_range = "0"

    def bal_word(gap):
        if gap is None: return "알 수 없는"
        if gap <= 3: return "매우 균형적인"
        if gap <= 8: return "비교적 균형적인"
        return "쏠림이 있는"

    # 기본 연령대 키워드 매핑
    overview_lines = []
    for ag in ["20s", "30s", "40s"]:
        if ag in top_info:
            label = ag.replace('s', '대')
            info = top_info[ag]
            if info.get("top2"):
                line = (f"**{label}**는 최근 12개월 기준 **{info['top1']}**에 관심이 가장 높고 (평균 {info['top1v']:.1f}), "
                        f"2위 **{info['top2']}** (평균 {info['top2v']:.1f})와의 격차는 {info['gap12']:.1f}입니다.")
            else:
                line = f"**{label}**는 최근 12개월 기준 **{info['top1']}**에 관심이 가장 높습니다 (평균 {info['top1v']:.1f})."
            overview_lines.append(line)

    overview_lines.extend([
        f"연령대별 선호가 가장 갈리는 여행지는 **{max_gap_dest}**로, 최대–최소 격차가 {max_gap_value:.1f}입니다.",
        f"반대로 연령대별 관심이 가장 비슷한 여행지는 **{min_gap_dest}** (격차 {min_gap_value:.1f})입니다.",
    ])

    heatmap_lines = [
        f"**{age_peak.replace('s','대')}**의 **{dest_peak}** 선호도가 전체 데이터 중 가장 높게 나타났습니다 (평균 {peak_value:.1f}).",
        f"전 연령대에서 고르게 높은 관심을 보이는 공통 관심지는 **{common_dest}** (범위: {common_range})입니다."
    ]

    return overview_lines, heatmap_lines

# 데이터 필터링
f_df = df[
    (df['age_group'].isin(selected_ages)) &
    (df['destination'].isin(selected_dests)) &
    (df['date'] >= sel_range[0]) &
    (df['date'] <= sel_range[1])
]

# KPI 및 인사이트 준비
max_d = pd.to_datetime(df['date'].max())
l12_t = (max_d - pd.DateOffset(months=11)).strftime('%Y-%m')
l12_df = f_df[f_df['date'] >= l12_t]

if not l12_df.empty:
    pivot_l12 = l12_df.pivot_table(index='destination', columns='age_group', values='ratio', aggfunc='mean')
    ov_ins, hm_ins = build_insights(f_df, l12_df, pivot_l12)
else:
    ov_ins, hm_ins = [], []

# 메인 콘텐츠
t1, t2, t3 = st.tabs(["📊 대시보드 요약", "🔥 관심도 히트맵", "📈 트렌드 심층분석"])

with t1:
    st.subheader("핵심 지표 (KPIs)")
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("분석 월수", f"{len(f_df['date'].unique())}개월")
    k2.metric("모니터링 대상", f"{len(f_df['destination'].unique())}개 지역")
    k3.metric("총 레코드", f"{len(f_df):,}건")
    k4.metric("평균 관심도", f"{f_df['ratio'].mean():.1f}")
    
    if ov_ins:
        with st.expander("💡 분석 인사이트 요약", expanded=True):
            for line in ov_ins:
                st.write(f"- {line}")

    st.divider()
    
    c_l, c_r = st.columns([1.5, 1])
    with c_l:
        st.markdown("#### 최근 1년 연령대별 선호도 비교")
        if not l12_df.empty:
            avg_l12 = l12_df.groupby(['age_group', 'destination'])['ratio'].mean().reset_index()
            fig = px.bar(avg_l12, x='destination', y='ratio', color='age_group',
                         barmode='group', template='plotly_white',
                         color_discrete_sequence=px.colors.qualitative.Bold)
            fig.update_layout(xaxis_title="여행지", yaxis_title="관심도 지수")
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("데이터가 없습니다.")

    with c_r:
        st.markdown("#### 연령별 관심 격차 (Gap Index)")
        if not l12_df.empty:
            pv = l12_df.pivot_table(index='destination', columns='age_group', values='ratio', aggfunc='mean')
            gap = (pv.max(axis=1) - pv.min(axis=1)).sort_values(ascending=False).to_frame(name="격차")
            st.dataframe(gap.style.background_gradient(cmap='YlOrRd'), use_container_width=True)

with t2:
    st.subheader("연령대 × 여행지 매트릭스 분석")
    
    if hm_ins:
        with st.expander("🔍 데이터 분포 주요 발견", expanded=True):
            for line in hm_ins:
                st.write(f"- {line}")

    pv_all = f_df.pivot_table(index='destination', columns='age_group', values='ratio', aggfunc='mean')
    
    fig_hm = px.imshow(pv_all, text_auto=".1f", color_continuous_scale='GnBu',
                       labels=dict(x="연령대", y="여행지", color="관심도"),
                       aspect="auto")
    st.plotly_chart(fig_hm, use_container_width=True)
    
    st.markdown("##### 상세 관심도 수치")
    st.dataframe(pv_all.style.highlight_max(axis=0, color='#93c5fd'), use_container_width=True)

with t3:
    st.subheader("시계열 검색량 추이")
    sel_dest = st.selectbox("집중 분석 대상 선택", all_dests)
    line_df = f_df[f_df['destination'] == sel_dest]
    
    fig_l = px.line(line_df, x='date', y='ratio', color='age_group', markers=True,
                    template='plotly_white', color_discrete_sequence=px.colors.qualitative.Safe)
    fig_l.update_layout(title=f"[{sel_dest}] 월별 관심도 변동")
    st.plotly_chart(fig_l, use_container_width=True)

    st.divider()
    
    st.subheader("최근 12개월 점유 추세")
    l12_line = line_df[line_df['date'] >= l12_t]
    if not l12_line.empty:
        fig_a = px.area(l12_line, x='date', y='ratio', color='age_group',
                        template='plotly_white', color_discrete_sequence=px.colors.qualitative.Pastel)
        st.plotly_chart(fig_a, use_container_width=True)

# 푸터
st.sidebar.divider()
st.sidebar.caption("Data: Naver Search Trend API")
st.sidebar.caption("Powered by Advanced Agentic Intelligence")

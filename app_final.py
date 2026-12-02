"""NEO RiskRadar: descriptive research dashboard, never submits orders."""
from pathlib import Path
import html
import tempfile
import time
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from refresh_policy import should_refresh, age_text, is_lo
from dashboard_utils import times, read_alerts, mode, query, TZ, LEVELS

# Ocean Tech & Stock Market Semantic Palette (Light Ocean Fintech)
OCEAN_PRIMARY = '#0284C7'
OCEAN_DEEP = '#0369A1'
OCEAN_ROYAL = '#1D4ED8'
OCEAN_CYAN = '#0EA5E9'
TEXT_NAVY = '#0C2340'
TEXT_MUTED = '#476282'
GRID_COLOR = '#E8F1FA'

COLORS = {
    'NORMAL': '#059669',
    'WATCH': '#D97706',
    'WARNING': '#EA580C',
    'HIGH': '#DC2626',
    'INSUFFICIENT_DATA': '#64748B',
}
SOFT_BG = {
    'NORMAL': '#ECFDF5',
    'WATCH': '#FFFBEB',
    'WARNING': '#FFF7ED',
    'HIGH': '#FEF2F2',
    'INSUFFICIENT_DATA': '#F1F5F9',
}
SOFT_BORDER = {
    'NORMAL': '#A7F3D0',
    'WATCH': '#FDE68A',
    'WARNING': '#FED7AA',
    'HIGH': '#FECACA',
    'INSUFFICIENT_DATA': '#CBD5E1',
}
LEVEL_ICONS = {
    'NORMAL': '●',
    'WATCH': '◐',
    'WARNING': '▲',
    'HIGH': '◆',
    'INSUFFICIENT_DATA': '◌',
}
LABELS = dict(zip(LEVELS, ['Bình thường', 'Theo dõi', 'Cảnh báo', 'Rủi ro cao', 'Thiếu dữ liệu']))

px.defaults.template = 'plotly_white'
px.defaults.color_discrete_sequence = [OCEAN_PRIMARY, OCEAN_ROYAL, OCEAN_CYAN, '#EA580C', '#DC2626']

NAMES = {
    'symbol': 'Mã CP',
    'risk_level': 'Mức rủi ro',
    'flag_count': 'Số tín hiệu',
    'coverage': 'Chiều có dữ liệu',
    'confirmed': 'Đã xác nhận',
    'partial_severe': 'Thiếu DL có rủi ro',
    'streak': 'Chuỗi snapshot',
    'spread_pct': 'Spread (%)',
    'obi': 'OBI',
    'daily_return_pct': 'Lợi suất ngày (%)',
    'relative_return_pp': 'So với VNINDEX (đpt)',
    'price_z': 'Z giá',
    'volume_z': 'Z khối lượng',
    'reasons': 'Nguyên nhân',
    'missing_dimensions': 'Chiều thiếu DL',
    'severe_count': 'Quan sát WARNING/HIGH',
    'confirmed_count': 'Quan sát xác nhận',
    'coverage_rate': 'Đủ dữ liệu (%)',
    'window': 'Khung phân tích',
    'window_end': 'Ngày chốt',
    'return_observations': 'Số lợi suất',
    'annual_return': 'Lợi suất năm (%)',
    'annual_volatility': 'Biến động năm (%)',
    'beta': 'Beta',
    'r_squared': 'R²',
    'sharpe': 'Sharpe',
    'max_drawdown': 'MDD (%)',
    'var_95': 'VaR 95% (%)',
    'cvar_95': 'CVaR 95% (%)',
    'annual_rf': 'Rf (%)',
    'correlation': 'Tương quan',
    'start_at': 'Bắt đầu',
    'end_at': 'Quan sát cuối',
    'observations': 'Số snapshot',
    'observed_duration_seconds': 'Thời lượng (giây)',
    'peak_level': 'Mức cao nhất',
    'trading_date': 'Ngày',
    'trading_phase': 'Giai đoạn',
    'episode_id': 'Mã đợt',
    'high_observations': 'Số HIGH',
    'left_censored': 'Chưa rõ bắt đầu',
    'right_censored': 'Chưa rõ kết thúc',
    'end_reason': 'Lý do kết thúc',
    'horizon_minutes': 'Khung (phút)',
    'total': 'Tổng',
    'valid': 'Hợp lệ',
    'mean_return_pct': 'Lợi suất TB (%)',
    'median_return_pct': 'Trung vị (%)',
    'negative_rate': 'Tỷ lệ giảm (%)',
    'loss_ge_05pct_rate': 'Giảm ≥0,5% (%)',
    'required_snapshots': 'Snapshot yêu cầu',
    'confirmed_observations': 'Quan sát xác nhận',
    'confirmed_episodes': 'Đợt xác nhận',
    'confirmation_rate_all': 'Tỷ lệ xác nhận (%)',
    'episodes_retained': 'Tỷ lệ giữ đợt (%)',
}

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data/processed'
DB = ROOT / 'data/riskradar.db'

CUSTOM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;600;700;800&display=swap');

.stApp {
    background:
        radial-gradient(1200px 420px at 50% -80px, rgba(14, 165, 233, 0.13), transparent 70%),
        linear-gradient(180deg, #EAF3FC 0%, #F3F8FE 320px, #F5F9FF 100%);
    color: #0C2340;
    font-family: 'Inter', 'Segoe UI', system-ui, -apple-system, sans-serif;
}
[data-testid="stHeader"] {
    background: rgba(234, 243, 252, 0.80);
    backdrop-filter: blur(12px);
}
.block-container {
    padding-top: 1.4rem;
    padding-bottom: 2.8rem;
    max-width: 1460px;
}
h1:not(.neo-hero-title), h2, h3, h4 {
    color: #0C2340 !important;
    font-weight: 700 !important;
    letter-spacing: -0.015em;
}

/* ================= SIDEBAR: FINTECH SAAS CONTROL DOCK ================= */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #E5F0FC 0%, #EEF5FD 55%, #F4F9FF 100%);
    border-right: 1px solid #C8DEF5;
}
/* Turn radio items into modern SaaS Navigation Pills */
[data-testid="stSidebar"] [role="radiogroup"] {
    gap: 7px !important;
}
[data-testid="stSidebar"] [role="radiogroup"] > label {
    background: rgba(255, 255, 255, 0.82) !important;
    border: 1px solid #CCE0F5 !important;
    border-radius: 11px !important;
    padding: 10px 13px !important;
    margin: 0 !important;
    width: 100% !important;
    transition: all 0.18s cubic-bezier(0.16, 1, 0.3, 1) !important;
    box-shadow: 0 2px 5px rgba(12, 35, 64, 0.03);
}
[data-testid="stSidebar"] [role="radiogroup"] > label:hover {
    border-color: #38BDF8 !important;
    background: #FFFFFF !important;
    transform: translateX(2px);
}
[data-testid="stSidebar"] [role="radiogroup"] > label > div:first-child {
    display: none !important;
}
[data-testid="stSidebar"] [role="radiogroup"] > label p {
    font-weight: 600 !important;
    font-size: 0.86rem !important;
    color: #1E3A5F !important;
}
[data-testid="stSidebar"] [role="radiogroup"] > label:has(input:checked) {
    background: linear-gradient(135deg, #043663 0%, #0369A1 50%, #0284C7 100%) !important;
    border-color: #38BDF8 !important;
    box-shadow: 0 6px 16px rgba(2, 132, 199, 0.26) !important;
}
[data-testid="stSidebar"] [role="radiogroup"] > label:has(input:checked) p {
    color: #FFFFFF !important;
    font-weight: 700 !important;
}

[data-testid="stSidebar"] .stButton > button {
    width: 100%;
    border-radius: 10px;
    border: 1px solid #BFD8F2;
    background: #FFFFFF;
    color: #0C2340;
    font-weight: 600;
    font-size: 0.84rem;
    padding: 0.48rem 0.8rem;
    transition: all 0.18s ease;
    box-shadow: 0 2px 6px rgba(2, 132, 199, 0.05);
}
[data-testid="stSidebar"] .stButton > button:hover {
    border-color: #0284C7;
    color: #0284C7;
    background: #F0F8FF;
    transform: translateY(-1px);
}
[data-testid="stSidebar"] .stButton > button[kind="primary"] {
    background: linear-gradient(135deg, #0369A1 0%, #0284C7 55%, #0EA5E9 100%);
    color: #FFFFFF !important;
    border: 1px solid rgba(125, 211, 252, 0.5);
    box-shadow: 0 5px 14px rgba(2, 132, 199, 0.28);
}
[data-testid="stSidebar"] .stButton > button[kind="primary"]:hover {
    filter: brightness(1.06);
    color: #FFFFFF !important;
}

/* Sidebar Brand Card */
.neo-sb-brand {
    background: linear-gradient(135deg, #041E3A 0%, #035388 58%, #0284C7 100%);
    border-radius: 14px;
    padding: 15px 16px;
    color: #FFFFFF !important;
    margin-bottom: 14px;
    box-shadow: 0 8px 20px rgba(3, 83, 136, 0.24);
    border: 1px solid rgba(56, 189, 248, 0.42);
}
.neo-sb-brand-title {
    font-size: 1.12rem;
    font-weight: 800;
    letter-spacing: 0.01em;
    color: #FFFFFF !important;
    display: flex;
    align-items: center;
    gap: 8px;
}
.neo-sb-dot {
    width: 9px;
    height: 9px;
    border-radius: 50%;
    background: #38BDF8;
    box-shadow: 0 0 10px #38BDF8;
    display: inline-block;
}
.neo-sb-sub {
    font-family: 'JetBrains Mono', Consolas, monospace;
    font-size: 0.67rem;
    letter-spacing: 0.1em;
    color: #BAE6FD !important;
    font-weight: 600;
    margin-top: 4px;
}
.neo-sb-sec {
    font-family: 'JetBrains Mono', Consolas, monospace;
    font-size: 0.68rem;
    font-weight: 700;
    letter-spacing: 0.09em;
    text-transform: uppercase;
    color: #0369A1;
    margin: 15px 0 7px 0;
    padding: 4px 8px;
    background: rgba(2, 132, 199, 0.08);
    border-left: 3px solid #0284C7;
    border-radius: 0 6px 6px 0;
}

/* ================= MODERN INPUTS, CONTAINERS, TABS ================= */
[data-testid="stVerticalBlockBorderWrapper"] {
    background: rgba(255, 255, 255, 0.94) !important;
    border: 1px solid #CBE0F6 !important;
    border-radius: 16px !important;
    padding: 16px 18px !important;
    box-shadow: 0 6px 22px rgba(7, 40, 74, 0.045) !important;
    backdrop-filter: blur(8px);
}
[data-baseweb="select"] > div,
[data-baseweb="input"] > div {
    background-color: #FFFFFF !important;
    border-color: #C4DCF4 !important;
    border-radius: 10px !important;
    box-shadow: 0 1px 3px rgba(12, 35, 64, 0.03) !important;
    transition: border-color 0.15s ease, box-shadow 0.15s ease !important;
}
[data-baseweb="select"] > div:focus-within,
[data-baseweb="input"] > div:focus-within {
    border-color: #0284C7 !important;
    box-shadow: 0 0 0 3px rgba(2, 132, 199, 0.15) !important;
}
[data-baseweb="tag"] {
    background: linear-gradient(135deg, #E0F2FE 0%, #BAE6FD 100%) !important;
    border: 1px solid #7DD3FC !important;
    border-radius: 7px !important;
    color: #075985 !important;
    font-weight: 600 !important;
}
[data-baseweb="tag"] span {
    color: #075985 !important;
}

/* Segmented Fintech Tabs */
.stTabs [data-baseweb="tab-list"] {
    gap: 6px;
    background: #E4EFFB;
    border: 1px solid #C8DEF5;
    padding: 5px;
    border-radius: 12px;
    margin-bottom: 8px;
}
.stTabs [data-baseweb="tab-highlight"],
.stTabs [data-baseweb="tab-border"] {
    display: none !important;
}
.stTabs [data-baseweb="tab"] {
    border-radius: 9px !important;
    padding: 8px 18px !important;
    font-weight: 600 !important;
    font-size: 0.87rem !important;
    color: #334E68 !important;
    transition: all 0.16s ease !important;
}
.stTabs [aria-selected="true"] {
    background: linear-gradient(135deg, #0369A1 0%, #0284C7 65%, #0EA5E9 100%) !important;
    color: #FFFFFF !important;
    box-shadow: 0 4px 12px rgba(2, 132, 199, 0.25) !important;
}
.stTabs [aria-selected="true"] p {
    color: #FFFFFF !important;
    font-weight: 700 !important;
}

/* Quant Research Expander Drawer */
[data-testid="stExpander"] {
    background: #FFFFFF !important;
    border: 1px solid #C8DEF5 !important;
    border-radius: 16px !important;
    overflow: hidden;
    box-shadow: 0 6px 20px rgba(7, 40, 74, 0.045) !important;
}
[data-testid="stExpander"] summary {
    background: linear-gradient(90deg, #EBF5FF 0%, #F7FBFF 100%) !important;
    padding: 13px 18px !important;
    border-bottom: 1px solid #DCEBFA;
}
[data-testid="stExpander"] summary p {
    font-weight: 700 !important;
    color: #073B6B !important;
    font-size: 0.93rem !important;
}

/* Chart Card Wrapper */
[data-testid="stPlotlyChart"] {
    background: #FFFFFF;
    border: 1px solid #CBE0F6;
    border-radius: 16px;
    padding: 8px 10px 4px 10px;
    box-shadow: 0 6px 20px rgba(7, 40, 74, 0.045), inset 0 1px 0 #FFFFFF;
    transition: box-shadow 0.18s ease, border-color 0.18s ease;
}
[data-testid="stPlotlyChart"]:hover {
    border-color: #93C5FD;
    box-shadow: 0 10px 26px rgba(2, 132, 199, 0.09);
}

.stDownloadButton > button {
    width: 100%;
    border-radius: 10px !important;
    border: 1px solid #0284C7 !important;
    color: #FFFFFF !important;
    background: linear-gradient(135deg, #0369A1 0%, #0284C7 60%, #0EA5E9 100%) !important;
    font-weight: 600 !important;
    box-shadow: 0 4px 12px rgba(2, 132, 199, 0.22) !important;
    transition: all 0.16s ease !important;
}
.stDownloadButton > button:hover {
    filter: brightness(1.06);
    transform: translateY(-1px);
}
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {
    color: #476282 !important;
}

/* ================= TOP HERO COVER BANNER ================= */
.neo-hero {
    background:
        radial-gradient(circle at 88% 18%, rgba(56, 189, 248, 0.30) 0%, rgba(56, 189, 248, 0) 48%),
        linear-gradient(120deg, #041C35 0%, #083B6B 48%, #0284C7 100%);
    border-radius: 18px;
    padding: 22px 26px;
    color: #FFFFFF !important;
    box-shadow: 0 12px 30px rgba(4, 28, 53, 0.20), inset 0 1px 0 rgba(186, 230, 253, 0.35);
    border: 1px solid rgba(56, 189, 248, 0.45);
    border-top: 3px solid #38BDF8;
    margin-bottom: 12px;
    position: relative;
    overflow: hidden;
}
.neo-hero::before {
    content: "";
    position: absolute;
    inset: 0;
    background-image:
        linear-gradient(rgba(125, 211, 252, 0.07) 1px, transparent 1px),
        linear-gradient(90deg, rgba(125, 211, 252, 0.07) 1px, transparent 1px);
    background-size: 26px 26px;
    pointer-events: none;
}
.neo-hero-top {
    position: relative;
    z-index: 1;
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 14px;
}
.neo-brand-wrap {
    display: flex;
    align-items: center;
    gap: 15px;
}
.neo-radar-logo {
    width: 52px;
    height: 52px;
    border-radius: 14px;
    background: linear-gradient(135deg, rgba(14, 165, 233, 0.30) 0%, rgba(56, 189, 248, 0.12) 100%);
    border: 1.5px solid rgba(125, 211, 252, 0.65);
    box-shadow: 0 0 20px rgba(56, 189, 248, 0.32), inset 0 0 12px rgba(56, 189, 248, 0.2);
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
}
.neo-eyebrow {
    font-family: 'JetBrains Mono', Consolas, monospace;
    font-size: 0.69rem;
    font-weight: 700;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: #7DD3FC !important;
    margin-bottom: 2px;
}
.neo-hero-title {
    font-size: 2.08rem !important;
    font-weight: 900 !important;
    line-height: 1.12 !important;
    letter-spacing: -0.02em;
    color: #FFFFFF !important;
    margin: 0 !important;
    padding: 0 !important;
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 10px;
    text-shadow: 0 2px 16px rgba(2, 132, 199, 0.55);
}
.neo-brand-neo {
    color: #FFFFFF !important;
    letter-spacing: 0.03em;
    text-shadow: 0 2px 14px rgba(255, 255, 255, 0.22);
}
.neo-brand-radar {
    color: #67E8F9 !important;
    letter-spacing: -0.01em;
    text-shadow: 0 0 20px rgba(56, 189, 248, 0.55);
}
.neo-version-pill {
    font-family: 'JetBrains Mono', Consolas, monospace;
    font-size: 0.72rem;
    font-weight: 700;
    background: rgba(56, 189, 248, 0.24);
    border: 1px solid rgba(125, 211, 252, 0.65);
    color: #F0F9FF !important;
    padding: 3px 10px;
    border-radius: 999px;
    letter-spacing: 0.06em;
    text-shadow: none;
}
.neo-hero-sub {
    font-size: 0.88rem;
    font-weight: 500;
    color: #E0F2FE !important;
    margin-top: 5px;
}
.neo-status-pill {
    font-family: 'JetBrains Mono', Consolas, monospace;
    font-size: 0.75rem;
    font-weight: 700;
    padding: 6px 14px;
    border-radius: 999px;
    display: inline-flex;
    align-items: center;
    gap: 6px;
    box-shadow: 0 2px 10px rgba(0, 0, 0, 0.15);
}
.neo-status-live {
    background: rgba(16, 185, 129, 0.26);
    border: 1px solid rgba(110, 231, 183, 0.75);
    color: #ECFDF5 !important;
}
.neo-status-hist {
    background: rgba(14, 165, 233, 0.24);
    border: 1px solid rgba(186, 230, 253, 0.6);
    color: #F0F9FF !important;
}
.neo-hero-meta {
    position: relative;
    z-index: 1;
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    margin-top: 15px;
    padding-top: 12px;
    border-top: 1px solid rgba(186, 230, 253, 0.24);
}
.neo-meta-chip {
    background: rgba(4, 28, 53, 0.36);
    border: 1px solid rgba(125, 211, 252, 0.28);
    border-radius: 9px;
    padding: 5px 11px;
    font-size: 0.78rem;
    color: #BAE6FD !important;
    display: inline-flex;
    align-items: center;
    gap: 6px;
}
.neo-meta-chip b {
    color: #FFFFFF !important;
}
.neo-mono {
    font-family: 'JetBrains Mono', Consolas, monospace;
    font-variant-numeric: tabular-nums;
}

/* Compliance Telemetry Bar */
.neo-disclaimer {
    background: linear-gradient(90deg, #E8F4FF 0%, #F3F9FF 100%);
    border: 1px solid #C2DDF8;
    border-radius: 12px;
    padding: 9px 14px;
    font-size: 0.8rem;
    color: #1E3A5F;
    margin-bottom: 16px;
    display: flex;
    align-items: center;
    gap: 10px;
    box-shadow: 0 2px 8px rgba(2, 132, 199, 0.04);
}
.neo-disc-tag {
    font-family: 'JetBrains Mono', Consolas, monospace;
    font-size: 0.66rem;
    font-weight: 800;
    letter-spacing: 0.06em;
    color: #0369A1;
    background: #FFFFFF;
    border: 1px solid #93C5FD;
    padding: 2px 8px;
    border-radius: 6px;
    white-space: nowrap;
}

/* ================= MODERN SECTION HEADER BAR ================= */
.neo-sec-hdr {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    margin: 22px 0 11px 0;
    padding: 8px 14px;
    background: linear-gradient(90deg, rgba(226, 240, 253, 0.85) 0%, rgba(244, 249, 255, 0.2) 100%);
    border-left: 4px solid #0284C7;
    border-radius: 0 10px 10px 0;
}
.neo-sec-left {
    display: flex;
    align-items: center;
    gap: 9px;
}
.neo-sec-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: #0284C7;
    box-shadow: 0 0 0 3px rgba(2, 132, 199, 0.18);
}
.neo-sec-title {
    font-size: 1.02rem;
    font-weight: 800;
    color: #0C2340;
    margin: 0;
    letter-spacing: -0.01em;
}
.neo-sec-tag {
    font-family: 'JetBrains Mono', Consolas, monospace;
    font-size: 0.67rem;
    font-weight: 700;
    letter-spacing: 0.07em;
    color: #0369A1;
    background: #FFFFFF;
    border: 1px solid #C5DCF5;
    padding: 2px 9px;
    border-radius: 999px;
}

/* ================= KPI RIBBON & STAT CARDS ================= */
.neo-kpi-card {
    background: linear-gradient(180deg, #FFFFFF 0%, #FAFCFF 100%);
    border: 1px solid #CEE2F7;
    border-radius: 15px;
    padding: 13px 15px;
    box-shadow: 0 5px 16px rgba(7, 40, 74, 0.045);
    transition: transform 0.16s ease, box-shadow 0.16s ease;
    position: relative;
    overflow: hidden;
}
.neo-kpi-card:hover {
    transform: translateY(-2px);
    box-shadow: 0 10px 22px rgba(2, 132, 199, 0.10);
}
.neo-kpi-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 6px;
}
.neo-kpi-label {
    font-size: 0.78rem;
    font-weight: 700;
    color: #334E68;
}
.neo-kpi-code {
    font-family: 'JetBrains Mono', Consolas, monospace;
    font-size: 0.65rem;
    font-weight: 700;
    padding: 2px 7px;
    border-radius: 999px;
}
.neo-kpi-val {
    font-family: 'JetBrains Mono', Consolas, monospace;
    font-size: 1.85rem;
    font-weight: 800;
    line-height: 1.12;
}
.neo-kpi-bar-track {
    height: 4px;
    background: #EDF3FA;
    border-radius: 999px;
    overflow: hidden;
    margin: 8px 0 5px 0;
}
.neo-kpi-sub {
    font-family: 'JetBrains Mono', Consolas, monospace;
    font-size: 0.7rem;
    color: #64748B;
}

/* Custom Fintech Telemetry Stat Card (replaces plain st.metric) */
.neo-stat-card {
    background: linear-gradient(180deg, #FFFFFF 0%, #F9FCFF 100%);
    border: 1px solid #CCE0F5;
    border-radius: 14px;
    padding: 13px 16px;
    box-shadow: 0 4px 14px rgba(7, 40, 74, 0.04);
    position: relative;
    overflow: hidden;
}
.neo-stat-card::before {
    content: "";
    position: absolute;
    left: 0;
    top: 0;
    bottom: 0;
    width: 4px;
    background: linear-gradient(180deg, #0284C7 0%, #38BDF8 100%);
}
.neo-stat-lbl {
    font-size: 0.74rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: #526D8A;
    margin-bottom: 5px;
}
.neo-stat-val {
    font-family: 'JetBrains Mono', Consolas, monospace;
    font-size: 1.48rem;
    font-weight: 800;
    color: #0C2340;
    font-variant-numeric: tabular-nums;
}

/* ================= MARKET INDEX TICKER BOARD CARD ================= */
.neo-idx-card {
    background:
        radial-gradient(circle at 96% 12%, rgba(14, 165, 233, 0.09) 0%, transparent 45%),
        linear-gradient(180deg, #FFFFFF 0%, #FAFCFF 100%);
    border: 1px solid #C9E0F6;
    border-radius: 16px;
    padding: 16px 20px;
    box-shadow: 0 6px 20px rgba(7, 40, 74, 0.05);
    margin-bottom: 12px;
}
.neo-idx-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
}
.neo-idx-badge {
    font-family: 'JetBrains Mono', Consolas, monospace;
    font-size: 0.92rem;
    font-weight: 800;
    color: #FFFFFF;
    background: linear-gradient(135deg, #035388 0%, #0284C7 100%);
    padding: 3px 11px;
    border-radius: 8px;
    letter-spacing: 0.04em;
}
.neo-idx-time {
    font-family: 'JetBrains Mono', Consolas, monospace;
    font-size: 0.72rem;
    color: #526D8A;
    background: #F0F7FF;
    border: 1px solid #D8E9FA;
    padding: 2px 8px;
    border-radius: 6px;
}
.neo-idx-main {
    display: flex;
    align-items: baseline;
    gap: 12px;
    margin: 11px 0 11px 0;
}
.neo-idx-val {
    font-family: 'JetBrains Mono', Consolas, monospace;
    font-size: 1.95rem;
    font-weight: 800;
    color: #0C2340;
    letter-spacing: -0.02em;
}
.neo-idx-chg {
    font-family: 'JetBrains Mono', Consolas, monospace;
    font-size: 0.86rem;
    font-weight: 700;
    padding: 4px 10px;
    border-radius: 999px;
}
.neo-breadth-bar {
    display: flex;
    height: 7px;
    gap: 2px;
    border-radius: 999px;
    overflow: hidden;
    background: #E2E8F0;
    margin-top: 6px;
}
.neo-breadth-legend {
    display: flex;
    justify-content: space-between;
    font-size: 0.73rem;
    font-weight: 600;
    margin-top: 7px;
    font-family: 'JetBrains Mono', Consolas, monospace;
}

/* ================= VN30 STOCK MATRIX TILES ================= */
.neo-grid {
    display: grid;
    grid-template-columns: repeat(6, minmax(0, 1fr));
    gap: 10px;
    margin: 6px 0 10px 0;
}
@media (max-width: 1100px) {
    .neo-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); }
}
.neo-tile {
    background: linear-gradient(180deg, #FFFFFF 0%, #FAFCFF 100%);
    border: 1px solid #CFE2F6;
    border-radius: 13px;
    padding: 10px 11px;
    box-shadow: 0 3px 10px rgba(12, 35, 64, 0.04);
    transition: all 0.16s cubic-bezier(0.16, 1, 0.3, 1);
    position: relative;
    overflow: hidden;
}
.neo-tile:hover {
    transform: translateY(-3px);
    box-shadow: 0 8px 18px rgba(2, 132, 199, 0.13);
    border-color: #7DD3FC;
}
.neo-tile-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
}
.neo-tile-sym {
    font-family: 'JetBrains Mono', Consolas, monospace;
    font-weight: 800;
    font-size: 0.94rem;
    color: #0C2340;
}
.neo-tile-ret {
    font-family: 'JetBrains Mono', Consolas, monospace;
    font-size: 0.69rem;
    font-weight: 700;
    padding: 1px 6px;
    border-radius: 5px;
}
.neo-tile-price {
    font-family: 'JetBrains Mono', Consolas, monospace;
    font-size: 0.83rem;
    font-weight: 700;
    color: #334E68;
    margin: 5px 0 6px 0;
}
.neo-tile-badge {
    display: block;
    width: 100%;
    text-align: center;
    font-size: 0.69rem;
    font-weight: 700;
    padding: 3px 6px;
    border-radius: 999px;
    margin-bottom: 6px;
}
.neo-tile-foot {
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-family: 'JetBrains Mono', Consolas, monospace;
    font-size: 0.66rem;
    color: #64748B;
    padding-top: 4px;
    border-top: 1px dashed #E2ECF7;
}
.neo-cov-dots {
    letter-spacing: 1px;
    font-size: 0.65rem;
}

/* ================= FINTECH QUANT DATA TABLE ================= */
.neo-table-card {
    background: #FFFFFF;
    border: 1px solid #C8DEF5;
    border-radius: 15px;
    overflow: hidden;
    box-shadow: 0 6px 20px rgba(7, 40, 74, 0.045);
    margin: 6px 0 12px 0;
}
.neo-table-scroll {
    max-height: 430px;
    overflow-x: auto;
    overflow-y: auto;
}
.neo-table {
    width: 100%;
    border-collapse: separate;
    border-spacing: 0;
    font-size: 0.81rem;
}
.neo-table thead th {
    position: sticky;
    top: 0;
    z-index: 2;
    background: linear-gradient(180deg, #ECF5FF 0%, #E1EEFC 100%);
    color: #073B6B;
    font-family: 'Inter', sans-serif;
    font-size: 0.71rem;
    font-weight: 800;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    padding: 10px 12px;
    border-bottom: 2px solid #BCD8F4;
    white-space: nowrap;
    text-align: left;
}
.neo-table thead th.num {
    text-align: right;
}
.neo-table tbody tr {
    transition: background 0.12s ease;
}
.neo-table tbody tr:nth-child(even) {
    background: #FAFDFE;
}
.neo-table tbody tr:hover {
    background: #EDF6FF !important;
}
.neo-table tbody td {
    padding: 8.5px 12px;
    border-bottom: 1px solid #EBF2FA;
    color: #1E3A5F;
    white-space: nowrap;
    vertical-align: middle;
}
.neo-table tbody td.num {
    text-align: right;
    font-family: 'JetBrains Mono', Consolas, monospace;
    font-variant-numeric: tabular-nums;
    font-size: 0.79rem;
    font-weight: 600;
}
.neo-sym-chip {
    font-family: 'JetBrains Mono', Consolas, monospace;
    font-weight: 800;
    font-size: 0.79rem;
    color: #035388;
    background: #E8F4FF;
    border: 1px solid #BAE0FD;
    padding: 2px 8px;
    border-radius: 6px;
    display: inline-block;
}
.neo-lvl-pill {
    font-family: 'JetBrains Mono', Consolas, monospace;
    font-size: 0.7rem;
    font-weight: 700;
    padding: 2.5px 9px;
    border-radius: 999px;
    display: inline-flex;
    align-items: center;
    gap: 5px;
}
.neo-bool-yes {
    font-family: 'JetBrains Mono', Consolas, monospace;
    font-size: 0.69rem;
    font-weight: 700;
    color: #0369A1;
    background: #E0F2FE;
    border: 1px solid #7DD3FC;
    padding: 2px 7px;
    border-radius: 999px;
}
.neo-bool-no {
    font-family: 'JetBrains Mono', Consolas, monospace;
    font-size: 0.74rem;
    color: #94A3B8;
}
.neo-reason-tag {
    display: inline-block;
    font-size: 0.7rem;
    font-weight: 600;
    color: #075985;
    background: #F0F8FF;
    border: 1px solid #C7E2FA;
    padding: 1.5px 7px;
    border-radius: 5px;
    margin-right: 4px;
}
.neo-mini-bar-wrap {
    display: inline-flex;
    align-items: center;
    gap: 7px;
}
.neo-mini-bar {
    width: 44px;
    height: 5px;
    background: #E2ECF6;
    border-radius: 999px;
    overflow: hidden;
    display: inline-block;
}
.neo-mini-bar > span {
    display: block;
    height: 100%;
    background: linear-gradient(90deg, #0284C7, #38BDF8);
    border-radius: 999px;
}
.neo-table-foot {
    background: #F4F9FF;
    border-top: 1px solid #DCEBFA;
    padding: 6px 14px;
    display: flex;
    justify-content: space-between;
    font-family: 'JetBrains Mono', Consolas, monospace;
    font-size: 0.69rem;
    color: #526D8A;
}

/* Deep Dive Stock Header & Diagnostic Flag Cards */
.neo-stock-banner {
    background:
        radial-gradient(circle at 95% 15%, rgba(14, 165, 233, 0.08) 0%, transparent 45%),
        linear-gradient(180deg, #FFFFFF 0%, #FAFCFF 100%);
    border: 1px solid #C8DEF5;
    border-left: 5px solid #0284C7;
    border-radius: 16px;
    padding: 16px 20px;
    box-shadow: 0 6px 20px rgba(7, 40, 74, 0.05);
    margin-bottom: 12px;
}
.neo-flag-card {
    background: linear-gradient(180deg, #FFFFFF 0%, #FAFCFF 100%);
    border: 1px solid #CEE2F7;
    border-radius: 14px;
    padding: 13px 14px;
    box-shadow: 0 4px 14px rgba(7, 40, 74, 0.04);
    transition: transform 0.15s ease;
}
.neo-flag-card:hover {
    transform: translateY(-2px);
}
</style>
"""


def fmt(v, suffix='', n=2):
    return 'N/A' if pd.isna(v) else f'{v:,.{n}f}{suffix}'


def signed_fmt(v, suffix='', n=2):
    if pd.isna(v):
        return 'N/A'
    sign = '+' if v > 0 else ''
    return f'{sign}{v:,.{n}f}{suffix}'


def price_tone(v):
    if pd.isna(v):
        return '#64748B', '#F1F5F9', '▬'
    if v > 0:
        return '#059669', '#ECFDF5', '▲'
    if v < 0:
        return '#DC2626', '#FEF2F2', '▼'
    return '#D97706', '#FFFBEB', '▬'


def section_header(title, tag='VN30 · QUANT'):
    st.markdown(
        f'<div class="neo-sec-hdr">'
        f'<div class="neo-sec-left"><span class="neo-sec-dot"></span><h3 class="neo-sec-title">{html.escape(title)}</h3></div>'
        f'<span class="neo-sec-tag">{html.escape(tag)}</span>'
        f'</div>',
        unsafe_allow_html=True,
    )


def render_stat_row(items):
    cols = st.columns(len(items))
    for col, (label, val) in zip(cols, items):
        col.markdown(
            f'<div class="neo-stat-card">'
            f'<div class="neo-stat-lbl">{html.escape(label)}</div>'
            f'<div class="neo-stat-val">{html.escape(str(val))}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )


def chart(fig, height=340, subtitle=''):
    raw_title = fig.layout.title.text or ''
    if subtitle and '<br>' not in raw_title:
        styled_title = f'<b>{raw_title}</b><br><span style="font-size:11.5px;color:#64748B;font-weight:500">{subtitle}</span>'
    else:
        styled_title = f'<b>{raw_title}</b>' if raw_title and '<b>' not in raw_title else raw_title

    visible_legends = sum(1 for tr in fig.data if getattr(tr, 'showlegend', True) is not False)
    has_legend = fig.layout.showlegend is not False and visible_legends > 1
    top_margin = (88 if subtitle else 74) if has_legend else (62 if subtitle else 48)

    fig.update_layout(
        template='plotly_white',
        paper_bgcolor='#FFFFFF',
        plot_bgcolor='#FAFCFF',
        font=dict(family='Inter, Segoe UI, sans-serif', color=TEXT_NAVY, size=12),
        title=dict(
            text=styled_title,
            font=dict(size=14, color=TEXT_NAVY, family='Inter, Segoe UI, sans-serif'),
            x=0.012,
            y=0.96,
            yref='container',
        ),
        height=height,
        margin=dict(l=16, r=22, t=top_margin, b=24),
        legend_title_text='',
        legend=dict(
            orientation='h',
            y=1.02,
            x=0.0,
            xanchor='left',
            yanchor='bottom',
            bgcolor='rgba(240, 247, 255, 0.9)',
            bordercolor='#D5E6F7',
            borderwidth=1,
            font=dict(size=11, color=TEXT_NAVY),
        ),
        hoverlabel=dict(
            bgcolor='#07223F',
            bordercolor='#38BDF8',
            font_size=12,
            font_family='JetBrains Mono, Consolas, monospace',
            font_color='#F8FAFC',
        ),
        barcornerradius=6,
        colorway=[OCEAN_PRIMARY, OCEAN_ROYAL, OCEAN_CYAN, '#EA580C', '#DC2626'],
    )
    fig.update_xaxes(
        gridcolor=GRID_COLOR,
        linecolor='#CFE2F6',
        zerolinecolor='#CBDDF1',
        showspikes=True,
        spikemode='across',
        spikesnap='cursor',
        spikecolor='#93C5FD',
        spikethickness=1,
        spikedash='dot',
        tickfont=dict(family='JetBrains Mono, Consolas, monospace', size=11, color='#476282'),
    )
    fig.update_yaxes(
        gridcolor=GRID_COLOR,
        linecolor='#CFE2F6',
        zerolinecolor='#CBDDF1',
        showspikes=True,
        spikecolor='#93C5FD',
        spikethickness=1,
        spikedash='dot',
        tickfont=dict(family='JetBrains Mono, Consolas, monospace', size=11, color='#476282'),
    )
    st.plotly_chart(fig, use_container_width=True, theme=None, config={'displaylogo': False})


def format_reasons(text):
    if pd.isna(text) or not str(text).strip():
        return 'Không'
    return (
        str(text)
        .replace('None observed', 'Chưa phát hiện tín hiệu')
        .replace('liquidity_flag', 'Thanh khoản')
        .replace('sell_pressure_flag', 'Áp lực bán')
        .replace('price_flag', 'Biến động giá')
        .replace('volume_flag', 'Khối lượng')
    )


SIGNED_COLS = {'daily_return_pct', 'relative_return_pp', 'mean_return_pct', 'median_return_pct', 'annual_return'}
PCT_BAR_COLS = {'coverage_rate', 'negative_rate', 'loss_ge_05pct_rate', 'confirmation_rate_all', 'episodes_retained', '__valid_rate__'}
BOOL_COLS = {'confirmed', 'partial_severe', 'left_censored', 'right_censored'}
INT_COLS = {
    'flag_count', 'streak', 'severe_count', 'confirmed_count', 'return_observations',
    'observations', 'observed_duration_seconds', 'episode_id', 'high_observations',
    'horizon_minutes', 'total', 'valid', 'required_snapshots', 'confirmed_observations',
    'confirmed_episodes',
}


def _render_cell(col_key, val):
    if col_key == 'symbol':
        return f'<td><span class="neo-sym-chip">{html.escape(str(val))}</span></td>'
    if col_key in ('risk_level', 'peak_level'):
        k = str(val)
        c = COLORS.get(k, '#64748B')
        bg = SOFT_BG.get(k, '#F1F5F9')
        bd = SOFT_BORDER.get(k, '#CBD5E1')
        ic = LEVEL_ICONS.get(k, '●')
        lbl = LABELS.get(k, k)
        return (
            f'<td><span class="neo-lvl-pill" style="color:{c};background:{bg};border:1px solid {bd}">'
            f'{ic} {html.escape(lbl)}</span></td>'
        )
    if col_key in BOOL_COLS:
        if pd.isna(val):
            return '<td><span class="neo-bool-no">N/A</span></td>'
        return (
            '<td><span class="neo-bool-yes">✓ Có</span></td>'
            if bool(val)
            else '<td><span class="neo-bool-no">—</span></td>'
        )
    if col_key == 'coverage':
        if pd.isna(val):
            return '<td class="num">N/A</td>'
        n_cov = max(0, min(4, int(round(float(val)))))
        dots = '<span style="color:#0284C7">' + ('●' * n_cov) + '</span><span style="color:#CBD5E1">' + ('●' * (4 - n_cov)) + '</span>'
        return f'<td class="num"><span style="margin-right:6px">{dots}</span>{n_cov}/4</td>'
    if col_key in PCT_BAR_COLS:
        if pd.isna(val):
            return '<td class="num">N/A</td>'
        fv = float(val)
        w = max(0.0, min(100.0, fv))
        return (
            f'<td class="num"><span class="neo-mini-bar-wrap">'
            f'<span class="neo-mini-bar"><span style="width:{w:.1f}%"></span></span>'
            f'<span>{fv:,.1f}%</span></span></td>'
        )
    if col_key in ('reasons', 'missing_dimensions'):
        s_val = str(val) if pd.notna(val) else 'Không'
        if s_val in ('Không', 'Không phát hiện', ''):
            return f'<td><span class="neo-bool-no">{html.escape(s_val or "Không")}</span></td>'
        tags = ''.join(f'<span class="neo-reason-tag">{html.escape(p.strip())}</span>' for p in s_val.split(';') if p.strip())
        return f'<td>{tags}</td>'
    if isinstance(val, (int, float)) or pd.api.types.is_number(val):
        if pd.isna(val):
            return '<td class="num" style="color:#94A3B8">N/A</td>'
        fv = float(val)
        if col_key in INT_COLS:
            return f'<td class="num">{int(round(fv)):,}</td>'
        if col_key in SIGNED_COLS:
            color = '#059669' if fv > 0 else '#DC2626' if fv < 0 else '#64748B'
            sign = '+' if fv > 0 else ''
            return f'<td class="num" style="color:{color}">{sign}{fv:,.3f}</td>'
        if col_key == 'obi' and fv <= -0.6:
            return f'<td class="num" style="color:#DC2626">{fv:,.3f}</td>'
        if col_key == 'price_z' and fv <= -2.0:
            return f'<td class="num" style="color:#DC2626">{fv:,.3f}</td>'
        if col_key == 'volume_z' and fv >= 2.0:
            return f'<td class="num" style="color:#EA580C">{fv:,.3f}</td>'
        return f'<td class="num">{fv:,.3f}</td>'
    return f'<td>{html.escape(str(val)) if pd.notna(val) else "N/A"}</td>'


def table(d, cols=None):
    x = (d[cols] if cols else d).copy()
    for k in ['coverage_rate', 'negative_rate', 'loss_ge_05pct_rate', 'confirmation_rate_all', 'episodes_retained']:
        if k in x:
            x[k] = x[k] * 100
    valid_renamed = False
    if 'horizon_minutes' in x and 'coverage' in x:
        x['coverage'] = x['coverage'] * 100
        x = x.rename(columns={'coverage': '__valid_rate__'})
        valid_renamed = True
    for k in ['start_at', 'end_at']:
        if k in x:
            x[k] = times(x[k]).dt.strftime('%d/%m %H:%M:%S')
    for k in ['reasons', 'missing_dimensions']:
        if k in x:
            x[k] = (
                x[k]
                .fillna('Không')
                .replace({'None observed': 'Không phát hiện'})
                .str.replace('liquidity_flag', 'Thanh khoản', regex=False)
                .str.replace('sell_pressure_flag', 'Áp lực bán', regex=False)
                .str.replace('price_flag', 'Giá', regex=False)
                .str.replace('volume_flag', 'Khối lượng', regex=False)
            )
    x = x.round(3)
    if x.empty:
        st.markdown(
            '<div class="neo-table-card" style="padding:18px;text-align:center;color:#526D8A;font-size:0.85rem">'
            '✓ Không có bản ghi nào khớp điều kiện lọc tại mốc quan sát này.'
            '</div>',
            unsafe_allow_html=True,
        )
        return

    raw_cols = list(x.columns)
    headers = []
    for ck in raw_cols:
        label = 'Tỷ lệ hợp lệ (%)' if (valid_renamed and ck == '__valid_rate__') else NAMES.get(ck, ck)
        is_num = (
            ck in INT_COLS
            or ck in SIGNED_COLS
            or ck in PCT_BAR_COLS
            or ck == 'coverage'
            or (pd.api.types.is_numeric_dtype(x[ck]) and ck not in BOOL_COLS)
        )
        cls = ' class="num"' if is_num else ''
        headers.append(f'<th{cls}>{html.escape(label)}</th>')

    rows_html = []
    for row in x.itertuples(index=False, name=None):
        cells = [_render_cell(ck, v) for ck, v in zip(raw_cols, row)]
        rows_html.append('<tr>' + ''.join(cells) + '</tr>')

    html_out = (
        '<div class="neo-table-card">'
        '<div class="neo-table-scroll">'
        '<table class="neo-table">'
        '<thead><tr>' + ''.join(headers) + '</tr></thead>'
        '<tbody>' + ''.join(rows_html) + '</tbody>'
        '</table>'
        '</div>'
        f'<div class="neo-table-foot"><span>NEO QUANT GRID · {len(x):,} DÒNG</span><span>CHUẨN HÓA MÚI GIỜ UTC+7</span></div>'
        '</div>'
    )
    st.markdown(html_out, unsafe_allow_html=True)


def refresh():
    # Build all derived files in staging; publish only after every step succeeds.
    from src.alert_engine_v2 import run as alerts
    from src.alert_history import run as history
    from src.validation import run as validation
    with tempfile.TemporaryDirectory(dir=DATA) as tmp:
        p = Path(tmp)
        alerts(DB, p)
        history(p / 'alert_series_v2.csv', p)
        validation(p / 'alert_series_v2.csv', p)
        for f in p.glob('*.csv'):
            f.replace(DATA / f.name)


def render_index_card(col, code, df_idx):
    x = df_idx[df_idx.index_code.eq(code)]
    if x.empty:
        col.info(f'{code}: Chưa có dữ liệu chỉ số tại mốc này')
        return
    r = x.iloc[-1]
    fg, bg, arrow = price_tone(r.percent_change)
    if any(pd.isna(r[k]) or r[k] < 0 for k in ['advances', 'no_change', 'declines']) or sum(r[k] for k in ['advances', 'no_change', 'declines']) <= 0:
        col.metric(code, fmt(r.index_value), signed_fmt(r.percent_change, '%'))
        col.caption(f'Nguồn {r.index_time} · Thu thập {r.time:%H:%M:%S} · Thiếu dữ liệu độ rộng thị trường')
        return
    adv = int(r.advances)
    noc = int(r.no_change)
    dec = int(r.declines)
    tot = max(1, adv + noc + dec)
    p_adv, p_noc, p_dec = 100 * adv / tot, 100 * noc / tot, 100 * dec / tot
    card_html = (
        f'<div class="neo-idx-card">'
        f'<div class="neo-idx-top">'
        f'<span class="neo-idx-badge">◈ {html.escape(code)}</span>'
        f'<span class="neo-idx-time">Nguồn {html.escape(str(r.index_time))} · Thu thập {r.time:%H:%M:%S}</span>'
        f'</div>'
        f'<div class="neo-idx-main">'
        f'<span class="neo-idx-val">{fmt(r.index_value)}</span>'
        f'<span class="neo-idx-chg" style="color:{fg};background:{bg};border:1px solid {fg}35">{arrow} {signed_fmt(r.percent_change, "%")}</span>'
        f'</div>'
        f'<div class="neo-breadth-bar">'
        f'<div style="width:{p_adv:.1f}%;background:#10B981;border-radius:999px"></div>'
        f'<div style="width:{p_noc:.1f}%;background:#F59E0B;border-radius:999px"></div>'
        f'<div style="width:{p_dec:.1f}%;background:#EF4444;border-radius:999px"></div>'
        f'</div>'
        f'<div class="neo-breadth-legend">'
        f'<span style="color:#059669">▲ Tăng: {adv} ({p_adv:.0f}%)</span>'
        f'<span style="color:#D97706">▬ Tham chiếu: {noc}</span>'
        f'<span style="color:#DC2626">▼ Giảm: {dec} ({p_dec:.0f}%)</span>'
        f'</div>'
        f'</div>'
    )
    col.markdown(card_html, unsafe_allow_html=True)


def main():
    st.set_page_config(page_title='NEO RiskRadar V3', page_icon='📊', layout='wide')
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

    # Sidebar Brand & Navigation
    st.sidebar.markdown(
        '<div class="neo-sb-brand">'
        '<div class="neo-sb-brand-title"><span class="neo-sb-dot"></span> NEO RiskRadar</div>'
        '<div class="neo-sb-sub">VN30 QUANT RISK TERMINAL · V3</div>'
        '</div>',
        unsafe_allow_html=True,
    )
    st.sidebar.markdown('<div class="neo-sb-sec">Điều hướng phân tích</div>', unsafe_allow_html=True)
    page_labels = {
        'Market Overview': '◈  Market Overview · Toàn cảnh',
        'Risk Screener': '⌖  Risk Screener · Bộ lọc rủi ro',
        'Stock Deep Dive': '∿  Stock Deep Dive · Chi tiết mã',
    }
    page = st.sidebar.radio(
        'Màn hình',
        ['Market Overview', 'Risk Screener', 'Stock Deep Dive'],
        format_func=lambda k: page_labels[k],
        label_visibility='collapsed',
    )

    time_box = st.sidebar.container()

    st.sidebar.markdown('<div class="neo-sb-sec">Đồng bộ & Hệ thống</div>', unsafe_allow_html=True)
    auto = (
        st.sidebar.checkbox(
            'Tự cập nhật trong LO (120 giây)',
            value=False,
            help='Chỉ khi có snapshot mới, đang trong LO và đang xem mốc mới nhất.',
        )
        if hasattr(st, 'fragment')
        else False
    )
    if not hasattr(st, 'fragment'):
        st.sidebar.caption('Phiên bản Streamlit này chưa hỗ trợ tự cập nhật; dùng nút thủ công.')

    pending = st.session_state.pop('auto_refresh_pending', False)
    manual = st.sidebar.button('⚡ Cập nhật phân tích từ SQLite', type='primary')
    if manual or (auto and pending):
        try:
            started = time.monotonic()
            with st.spinner('Tính lại cảnh báo, lịch sử và kiểm chứng…'):
                refresh()
            st.session_state['refresh_elapsed'] = time.monotonic() - started
            st.session_state['refresh_at'] = pd.Timestamp.now(tz=TZ)
            if auto and pending:
                st.session_state.pop('v3_day', None)
                st.session_state.pop('v3_stamp', None)
            st.sidebar.success(f"Đã cập nhật · {st.session_state['refresh_elapsed']:.1f} giây")
        except Exception as e:
            st.sidebar.error(f'Cập nhật thất bại: {type(e).__name__}: {e}')

    st.sidebar.button('🔄 Đọc lại kết quả đã lưu')
    if 'refresh_at' in st.session_state:
        st.sidebar.caption(
            f"Lần tính lại: {st.session_state['refresh_at']:%d/%m %H:%M:%S} · {st.session_state['refresh_elapsed']:.1f} giây"
        )
    st.sidebar.caption('Chế độ Read-Only từ SQLite · Không gọi API trực tiếp · Không gửi lệnh giao dịch.')

    try:
        d = read_alerts(DATA / 'alert_series_v2.csv')
    except Exception as e:
        st.error(f'Không đọc được dữ liệu cảnh báo: {e}')
        return
    if d.empty:
        st.warning('Chưa có snapshot LO để hiển thị.')
        return

    with time_box:
        st.markdown('<div class="neo-sb-sec">Mốc quan sát (Snapshot LO)</div>', unsafe_allow_html=True)
        if st.button('⏭ Về snapshot mới nhất'):
            st.session_state.pop('v3_day', None)
            st.session_state.pop('v3_stamp', None)
        days = d.sort_values('time').trading_date.unique().tolist()
        day = st.selectbox('Ngày giao dịch', days, index=len(days) - 1, key='v3_day')
        a = d[d.trading_date.eq(day)]
        stamps = sorted(a.time.unique())
        stamp = st.selectbox(
            'Snapshot LO',
            stamps,
            index=len(stamps) - 1,
            format_func=lambda t: pd.Timestamp(t).strftime('%H:%M:%S'),
            key='v3_stamp',
        )

    stamp = pd.Timestamp(stamp)
    now = pd.Timestamp.now(tz=TZ)
    s = a[a.time.eq(stamp)].copy()
    before = d[d.time.le(stamp)].copy()

    cur_mode = mode(stamp, now, stamp == d.time.max())
    status_text = {
        'HISTORICAL': 'XEM LẠI LỊCH SỬ',
        'HISTORICAL / STALE': 'DỮ LIỆU LƯU TRỮ / NGOÀI PHIÊN',
        'RECENT LO SNAPSHOT': 'SNAPSHOT LO GẦN ĐÂY (KHÔNG XÁC NHẬN KẾT NỐI API)',
    }[cur_mode]
    pill_cls = 'neo-status-live' if cur_mode == 'RECENT LO SNAPSHOT' else 'neo-status-hist'

    try:
        newest_raw = query(DB, 'SELECT MAX(collected_at) AS stamp FROM stock_snapshots').stamp.iloc[0]
        sqlite_txt = f"{pd.Timestamp(newest_raw).tz_convert(TZ):%d/%m/%Y %H:%M:%S} UTC+7"
    except Exception:
        sqlite_txt = 'Đang xem CSV đã lưu (SQLite ngoại tuyến)'

    cov_full = int(s.coverage.eq(4).sum())
    age_str = age_text((now - stamp).total_seconds())

    # Top Ocean Tech Terminal Header
    radar_svg = (
        '<svg width="30" height="30" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">'
        '<circle cx="12" cy="12" r="9.5" stroke="#7DD3FC" stroke-width="1.6" stroke-opacity="0.85"/>'
        '<circle cx="12" cy="12" r="5.5" stroke="#38BDF8" stroke-width="1.4" stroke-dasharray="3 2"/>'
        '<path d="M12 12L18.5 5.5" stroke="#67E8F9" stroke-width="2" stroke-linecap="round"/>'
        '<circle cx="12" cy="12" r="2.2" fill="#FFFFFF"/>'
        '<circle cx="16.5" cy="7.5" r="1.8" fill="#38BDF8"/>'
        '</svg>'
    )
    st.markdown(
        f'<div class="neo-hero">'
        f'<div class="neo-hero-top">'
        f'<div class="neo-brand-wrap">'
        f'<div class="neo-radar-logo">{radar_svg}</div>'
        f'<div>'
        f'<div class="neo-eyebrow">VN30 QUANTITATIVE RISK SURVEILLANCE</div>'
        f'<div class="neo-hero-title">'
        f'<span><span class="neo-brand-neo">NEO</span> <span class="neo-brand-radar">RiskRadar</span></span>'
        f'<span class="neo-version-pill">V3 · OCEAN TECH</span>'
        f'</div>'
        f'<div class="neo-hero-sub">Hệ thống giám sát rủi ro đa chiều rổ VN30 · NEO Market Feed × SSI FastConnect V3</div>'
        f'</div>'
        f'</div>'
        f'<span class="neo-status-pill {pill_cls}">● {html.escape(status_text)}</span>'
        f'</div>'
        f'<div class="neo-hero-meta">'
        f'<span class="neo-meta-chip">🕒 Snapshot: <b class="neo-mono">{stamp:%d/%m/%Y %H:%M:%S} UTC+7</b></span>'
        f'<span class="neo-meta-chip">⏱ Độ trễ mốc xem: <b class="neo-mono">{html.escape(age_str)}</b></span>'
        f'<span class="neo-meta-chip">📡 Độ phủ 4 chiều: <b class="neo-mono">{cov_full}/{len(s)} mã</b></span>'
        f'<span class="neo-meta-chip">🗄 SQLite mới nhất: <b class="neo-mono">{html.escape(sqlite_txt)}</b></span>'
        f'</div>'
        f'</div>'
        f'<div class="neo-disclaimer">'
        f'<span class="neo-disc-tag">COMPLIANCE · READ-ONLY</span>'
        f'<span>Cảnh báo chỉ tính trong phiên khớp lệnh liên tục (LO), phản ánh trạng thái quan sát mô tả tại thời điểm thu thập — không phải xác suất thua lỗ hay khuyến nghị mua/bán.</span>'
        f'</div>',
        unsafe_allow_html=True,
    )

    if auto:
        @st.fragment(run_every=120)
        def poll():
            current = pd.Timestamp.now(tz=TZ)
            if stamp != d.time.max():
                st.caption('⏸ Tự cập nhật tạm dừng khi xem lịch sử. Chọn "Về snapshot mới nhất" để tiếp tục.')
                return
            if not is_lo(current):
                st.caption('⏳ Tự cập nhật đang chờ phiên khớp lệnh liên tục (LO).')
                return
            try:
                q = query(
                    DB,
                    "SELECT MAX(collected_at) AS stamp FROM stock_snapshot_quality WHERE trading_date_matches=1 AND phase IN ('morning','afternoon')",
                )
                candidate = q.stamp.iloc[0]
                if should_refresh(current, candidate, d.time.max()) and time.monotonic() - st.session_state.get('last_auto_attempt', -1e9) >= 120:
                    st.session_state['last_auto_attempt'] = time.monotonic()
                    st.session_state['auto_refresh_pending'] = True
                    st.rerun(scope='app')
                st.caption('🔄 Tự cập nhật: kiểm tra dữ liệu LO mới mỗi 120 giây.')
            except Exception as e:
                st.caption(f'Không kiểm tra được dữ liệu mới: {type(e).__name__}')

        poll()

    # 5-Level Risk Summary Ribbon (with mini progress bar)
    total_stocks = max(1, len(s))
    cols = st.columns(5)
    for c, l in zip(cols, LEVELS):
        cnt = int(s.risk_level.eq(l).sum())
        pct = 100 * cnt / total_stocks
        c.markdown(
            f'<div class="neo-kpi-card" style="border-top:4px solid {COLORS[l]}">'
            f'<div class="neo-kpi-head">'
            f'<span class="neo-kpi-label">{html.escape(LABELS[l])}</span>'
            f'<span class="neo-kpi-code" style="color:{COLORS[l]};background:{SOFT_BG[l]};border:1px solid {SOFT_BORDER[l]}">{LEVEL_ICONS[l]} {l if l != "INSUFFICIENT_DATA" else "NO DATA"}</span>'
            f'</div>'
            f'<div class="neo-kpi-val" style="color:{COLORS[l]}">{cnt}</div>'
            f'<div class="neo-kpi-bar-track"><div style="width:{pct:.1f}%;height:100%;background:{COLORS[l]};border-radius:999px"></div></div>'
            f'<div class="neo-kpi-sub">{pct:.1f}% rổ VN30 · {cnt}/{len(s)} mã</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

    def load(name):
        try:
            return pd.read_csv(DATA / (name + '.csv'), low_memory=False)
        except Exception as exc:
            st.warning(f'Không đọc được {name}.csv ({type(exc).__name__}). Hãy cập nhật phân tích hoặc kiểm tra file.')
            return pd.DataFrame()

    if page == 'Market Overview':
        section_header('Chỉ số thị trường & Độ rộng nội phiên', 'MARKET PULSE · INTRADAY')
        try:
            m = query(DB, 'SELECT * FROM market_snapshots WHERE collected_at<=? ORDER BY collected_at', (stamp.isoformat(),))
            m['time'] = times(m.collected_at)
            m = m[m.time.dt.strftime('%d/%m/%Y').eq(day)]
            mc = st.columns(2)
            for c, code in zip(mc, ['VNINDEX', 'VN30']):
                render_index_card(c, code, m)
            if not m.empty:
                b = (
                    m.groupby('index_code')
                    .tail(1)
                    .melt(id_vars='index_code', value_vars=['advances', 'no_change', 'declines'], var_name='Nhóm', value_name='Số mã')
                )
                valid_b = b.groupby('index_code')['Số mã'].transform(lambda v: v.notna().all() and v.ge(0).all() and v.sum() > 0)
                if not valid_b.all():
                    st.warning('Không hiển thị tỷ trọng độ rộng cho chỉ số có dữ liệu thiếu hoặc không hợp lệ.')
                b = b[valid_b].copy()
                b['Nhóm'] = b['Nhóm'].map({'advances': 'Tăng', 'no_change': 'Tham chiếu', 'declines': 'Giảm'})
                b['Tỷ lệ (%)'] = 100 * b['Số mã'] / b.groupby('index_code')['Số mã'].transform('sum').replace(0, float('nan'))
                left, right = st.columns([1, 2])
                with left:
                    fig_b = px.bar(
                        b,
                        y='index_code',
                        x='Tỷ lệ (%)',
                        color='Nhóm',
                        orientation='h',
                        barmode='stack',
                        hover_data=['Số mã'],
                        text=b['Tỷ lệ (%)'].map(lambda v: f'{v:.0f}%' if pd.notna(v) and v >= 9 else ''),
                        color_discrete_map={'Tăng': '#10B981', 'Tham chiếu': '#F59E0B', 'Giảm': '#EF4444'},
                        category_orders={'Nhóm': ['Tăng', 'Tham chiếu', 'Giảm']},
                        labels={'index_code': 'Chỉ số', 'Tỷ lệ (%)': 'Tỷ trọng (%)'},
                        title='Cơ cấu độ rộng thị trường (%)',
                    )
                    fig_b.update_traces(textposition='inside', insidetextanchor='middle', textfont=dict(color='#FFFFFF', size=11, family='JetBrains Mono, monospace'))
                    chart(fig_b, subtitle='Phân bổ Tăng / Tham chiếu / Giảm tại snapshot')

                m['phase'] = m.time.dt.hour.ge(13).map({True: 'Chiều', False: 'Sáng'})
                with right:
                    fig_m = go.Figure()
                    palette_idx = {'VNINDEX': (OCEAN_PRIMARY, 'rgba(2, 132, 199, 0.10)'), 'VN30': ('#1D4ED8', 'rgba(29, 78, 216, 0.05)')}
                    for code in ['VNINDEX', 'VN30']:
                        sub_c = m[m.index_code.eq(code)]
                        col_hex, fill_rgba = palette_idx[code]
                        first_phase = True
                        for _, part in sub_c.groupby('phase', sort=False):
                            fig_m.add_trace(
                                go.Scatter(
                                    x=part.time,
                                    y=part.percent_change,
                                    mode='lines',
                                    name=code,
                                    legendgroup=code,
                                    showlegend=first_phase,
                                    line=dict(color=col_hex, width=2.5, shape='linear'),
                                    fill='tozeroy' if code == 'VNINDEX' else None,
                                    fillcolor=fill_rgba if code == 'VNINDEX' else None,
                                    hovertemplate=f'<b>{code}</b> · %{{x|%H:%M:%S}}<br>Biến động: %{{y:+.2f}}%<extra></extra>',
                                )
                            )
                            first_phase = False
                        if not sub_c.empty:
                            last_pt = sub_c.iloc[-1]
                            fig_m.add_trace(
                                go.Scatter(
                                    x=[last_pt.time],
                                    y=[last_pt.percent_change],
                                    mode='markers',
                                    showlegend=False,
                                    legendgroup=code,
                                    marker=dict(size=8, color=col_hex, line=dict(width=2, color='#FFFFFF')),
                                    hoverinfo='skip',
                                )
                            )
                    fig_m.add_hline(y=0, line_dash='dash', line_color='#94A3B8', line_width=1.2)
                    fig_m.update_layout(title='Diễn biến VNINDEX & VN30 so với tham chiếu (%)', xaxis_title='Giờ', yaxis_title='Biến động (%)')
                    chart(fig_m, subtitle='Chuỗi nội phiên ngắt nghỉ trưa · Múi giờ UTC+7')
        except Exception as e:
            st.warning(f'Chưa hiển thị chỉ số SQLite: {e}')

        section_header('Bản đồ radar rủi ro VN30', 'HEATMAP · 30 TICKERS')
        with st.container(border=True):
            cells = []
            for r in s.sort_values('symbol').itertuples():
                lvl = r.risk_level
                fg_ret, bg_ret, arr = price_tone(r.daily_return_pct)
                ret_str = f'{arr} {signed_fmt(r.daily_return_pct, "%")}' if pd.notna(r.daily_return_pct) else 'N/A'
                px_str = fmt(r.close_price, ' đ', n=0)
                tile_border = f'1.5px solid {COLORS[lvl]}' if lvl in ('WARNING', 'HIGH') else '1px solid #D5E5F6'
                n_cov = max(0, min(4, int(r.coverage)))
                dots = (
                    '<span class="neo-cov-dots"><span style="color:#0284C7">'
                    + ('●' * n_cov)
                    + '</span><span style="color:#CBD5E1">'
                    + ('●' * (4 - n_cov))
                    + '</span></span>'
                )
                cells.append(
                    f'<div class="neo-tile" style="border:{tile_border};border-top:4px solid {COLORS[lvl]}">'
                    f'<div class="neo-tile-top">'
                    f'<span class="neo-tile-sym">{html.escape(r.symbol)}</span>'
                    f'<span class="neo-tile-ret" style="color:{fg_ret};background:{bg_ret}">{ret_str}</span>'
                    f'</div>'
                    f'<div class="neo-tile-price">{px_str}</div>'
                    f'<span class="neo-tile-badge" style="color:{COLORS[lvl]};background:{SOFT_BG[lvl]};border:1px solid {SOFT_BORDER[lvl]}">{LEVEL_ICONS[lvl]} {html.escape(LABELS[lvl])}</span>'
                    f'<div class="neo-tile-foot"><span>{r.flag_count} cờ</span><span>{dots} {n_cov}/4</span></div>'
                    f'</div>'
                )
            st.markdown('<div class="neo-grid">' + ''.join(cells) + '</div>', unsafe_allow_html=True)
            st.caption('Viền nổi bật: mã đang ở mức Cảnh báo / Rủi ro cao. Chấm xanh (●) thể hiện số chiều đủ dữ liệu trên 4 chiều; ô xám là thiếu dữ liệu.')

        section_header('Điểm chú ý tại snapshot & Thống kê lũy kế', 'SURVEILLANCE LOG')
        table(
            s[(s.flag_count.ge(2)) | (s.coverage.lt(4))].sort_values('flag_count', ascending=False),
            ['symbol', 'risk_level', 'flag_count', 'coverage', 'reasons', 'missing_dimensions'],
        )
        render_stat_row(
            [
                ('Tổng quan sát đến snapshot', f'{len(before):,}'),
                ('Tỷ lệ đủ 4 chiều dữ liệu', fmt(before.coverage.eq(4).mean() * 100, '%')),
                ('Quan sát WARNING / HIGH', f"{int(before.risk_level.isin(['WARNING', 'HIGH']).sum()):,}"),
            ]
        )
        st.markdown('<div style="height:10px"></div>', unsafe_allow_html=True)
        agg = before.groupby(['trading_date', 'risk_level']).size().reset_index(name='count')
        fig_agg = px.bar(
            agg,
            x='trading_date',
            y='count',
            color='risk_level',
            color_discrete_map=COLORS,
            category_orders={'risk_level': LEVELS},
            labels={'trading_date': 'Ngày giao dịch', 'count': 'Số quan sát', 'risk_level': 'Mức rủi ro'},
            title='Phân bố mức cảnh báo lũy kế đến snapshot đang xem',
        )
        fig_agg.update_layout(bargap=0.32)
        chart(fig_agg, subtitle='Tổng hợp theo ngày giao dịch tính tới mốc đang chọn')

    elif page == 'Risk Screener':
        section_header('Bộ lọc đa chiều rổ VN30', 'MULTI-FACTOR SCREENER')
        with st.container(border=True):
            f1, f2 = st.columns([1, 2])
            with f1:
                search = st.text_input('🔍 Tìm mã cổ phiếu', placeholder='VD: FPT, VCB, HPG...').strip().upper()
            with f2:
                sel = st.multiselect('Mức cảnh báo', LEVELS, default=LEVELS, format_func=lambda k: LABELS[k])
            ck1, ck2, ck3 = st.columns([1.25, 1.45, 0.9])
            with ck1:
                only = st.checkbox('Chỉ cảnh báo xác nhận (≥2 snapshot liên tiếp)')
            with ck2:
                partial = st.checkbox('Chỉ thiếu dữ liệu nhưng có ≥2 tín hiệu')

            x = s[s.risk_level.isin(sel)]
            x = x[x.symbol.str.contains(search, regex=False)] if search else x
            x = x[x.confirmed] if only else x
            x = x[x.partial_severe] if partial else x
            x = x.sort_values(['flag_count', 'coverage'], ascending=False)

            fields = [
                'symbol', 'risk_level', 'flag_count', 'coverage', 'confirmed', 'partial_severe',
                'streak', 'spread_pct', 'obi', 'daily_return_pct', 'relative_return_pp',
                'price_z', 'volume_z', 'reasons', 'missing_dimensions',
            ]
            with ck3:
                st.download_button(
                    f'⬇ Xuất CSV ({len(x)} mã)',
                    x[['trading_date', 'collected_at', *fields]].to_csv(index=False).encode('utf-8-sig'),
                    'risk_screen_v3.csv',
                    'text/csv',
                )

        table(x, fields)

        section_header('Không gian rủi ro Thanh khoản & Áp lực bán', 'LIQUIDITY × ORDER BOOK')
        fig = px.scatter(
            x,
            x='spread_pct',
            y='obi',
            color='risk_level',
            hover_name='symbol',
            text='symbol',
            color_discrete_map=COLORS,
            category_orders={'risk_level': LEVELS},
            labels={'spread_pct': 'Spread (%)', 'obi': 'Order Book Imbalance (OBI)', 'risk_level': 'Mức rủi ro'},
            title='Bản đồ phân tán Spread (%) và OBI tại snapshot',
        )
        fig.update_traces(
            marker=dict(size=12, opacity=0.92, line=dict(width=1.8, color='#FFFFFF')),
            textposition='top center',
            textfont=dict(family='JetBrains Mono, monospace', size=10, color='#334E68'),
        )
        p = s.spread_p90.dropna()
        x_max = float(x.spread_pct.max()) * 1.08 if not x.spread_pct.dropna().empty else 1.0
        if len(p):
            p90_val = float(p.iloc[0])
            fig.add_shape(
                type='rect',
                x0=p90_val,
                x1=max(x_max, p90_val * 1.15),
                y0=-1.05,
                y1=-0.6,
                fillcolor='rgba(220, 38, 38, 0.06)',
                line=dict(width=0),
                layer='below',
            )
            fig.add_vline(x=p90_val, line_dash='dash', line_color='#EA580C', line_width=1.5, annotation_text='P90 Spread', annotation_position='top right')
        fig.add_hline(y=-0.6, line_dash='dash', line_color='#DC2626', line_width=1.5, annotation_text='Ngưỡng OBI −0,6', annotation_position='bottom left')
        chart(fig, height=390, subtitle='Vùng tô đỏ góc dưới-phải: đồng thời vượt ngưỡng P90 Spread và áp lực bán OBI ≤ −0,6')

        section_header('Tần suất cảnh báo lũy kế đến snapshot đã chọn', 'FREQUENCY RANKING')
        h = (
            before.groupby('symbol')
            .agg(
                severe_count=('risk_level', lambda v: v.isin(['WARNING', 'HIGH']).sum()),
                confirmed_count=('confirmed', 'sum'),
                coverage_rate=('coverage', lambda v: v.eq(4).mean()),
            )
            .reset_index()
        )
        left_t, right_c = st.columns([1.18, 1])
        with left_t:
            table(h.sort_values('severe_count', ascending=False))
        with right_c:
            top10 = h.nlargest(10, 'severe_count').sort_values('severe_count')
            fig_top = px.bar(
                top10,
                x='severe_count',
                y='symbol',
                orientation='h',
                text='severe_count',
                color='severe_count',
                color_continuous_scale=['#38BDF8', '#0284C7', '#035388'],
                labels={'severe_count': 'Quan sát WARNING/HIGH', 'symbol': 'Mã CP'},
                title='Top 10 mã có nhiều quan sát WARNING/HIGH',
            )
            fig_top.update_coloraxes(showscale=False)
            fig_top.update_traces(textposition='outside', cliponaxis=False, textfont=dict(family='JetBrains Mono, monospace', size=11, color='#0C2340'))
            chart(fig_top, height=410, subtitle='Xếp hạng lũy kế từ đầu mẫu đến mốc snapshot đang chọn')

    else:
        symbols = sorted(s.symbol.unique())
        with st.container(border=True):
            sel_col, info_col = st.columns([1, 2.4])
            with sel_col:
                symbol = st.selectbox('📌 Chọn mã cổ phiếu phân tích', symbols, index=symbols.index('MCH') if 'MCH' in symbols else 0)
            r = s[s.symbol.eq(symbol)].iloc[0]
            h = a[a.symbol.eq(symbol) & a.time.le(stamp)]
            lvl = r.risk_level
            fg_ret, bg_ret, arr = price_tone(r.daily_return_pct)
            confirm_badge = 'ĐÃ XÁC NHẬN (≥2 SNAPSHOT)' if r.confirmed else 'CHƯA XÁC NHẬN'
            confirm_color = '#DC2626' if r.confirmed else '#0369A1'
            confirm_bg = '#FEF2F2' if r.confirmed else '#E0F2FE'
            with info_col:
                st.markdown(
                    f'<div style="padding-top:4px">'
                    f'<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px">'
                    f'<div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">'
                    f'<span class="neo-mono" style="font-size:1.55rem;font-weight:800;color:#0C2340">{html.escape(symbol)}</span>'
                    f'<span class="neo-lvl-pill" style="font-size:0.78rem;color:{COLORS[lvl]};background:{SOFT_BG[lvl]};border:1px solid {SOFT_BORDER[lvl]}">{LEVEL_ICONS[lvl]} {html.escape(LABELS[lvl])} ({html.escape(lvl)})</span>'
                    f'<span class="neo-mono" style="font-size:0.73rem;font-weight:700;padding:3px 9px;border-radius:999px;color:{confirm_color};background:{confirm_bg}">Chuỗi: {r.streak} · {confirm_badge}</span>'
                    f'</div>'
                    f'<div class="neo-mono" style="font-size:0.82rem;font-weight:700;color:{fg_ret};background:{bg_ret};padding:4px 11px;border-radius:999px;border:1px solid {fg_ret}30">'
                    f'{arr} {signed_fmt(r.daily_return_pct, "%")} · vs VNINDEX: {signed_fmt(r.relative_return_pp, " đpt")}'
                    f'</div>'
                    f'</div>'
                    f'<div style="margin-top:8px;font-size:0.82rem;color:#334E68">'
                    f'<b>Tín hiệu ghi nhận:</b> {html.escape(format_reasons(r.reasons))} &nbsp;·&nbsp; '
                    f'<b>Chiều thiếu dữ liệu:</b> {html.escape(format_reasons(r.missing_dimensions) if pd.notna(r.missing_dimensions) and str(r.missing_dimensions).strip() else "Không")}'
                    f'</div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )

        st.markdown('<div style="height:8px"></div>', unsafe_allow_html=True)
        render_stat_row(
            [
                ('Giá quan sát (VND)', fmt(r.close_price, ' đ', n=0)),
                ('Chênh lệch Spread', fmt(r.spread_pct, '%')),
                ('Mất cân bằng sổ lệnh (OBI)', fmt(r.obi)),
                ('Số chiều vượt ngưỡng', f'{r.flag_count}/4'),
            ]
        )

        section_header('Chẩn đoán 4 chiều rủi ro vi cấu trúc', '4D MICROSTRUCTURE DIAGNOSTICS')
        flag_specs = [
            ('liquidity_flag', 'Thanh khoản (Spread)', f"Spread: {fmt(r.spread_pct, '%')} · P90: {fmt(r.spread_p90, '%')}"),
            ('sell_pressure_flag', 'Áp lực bán (OBI)', f'OBI hiện tại: {fmt(r.obi)} · Ngưỡng: ≤ −0.60'),
            ('price_flag', 'Biến động giá', f'Z giá: {fmt(r.price_z)} · Ngày: {signed_fmt(r.daily_return_pct, "%")}'),
            ('volume_flag', 'Đột biến khối lượng', f'Z khối lượng: {fmt(r.volume_z)} · Ngưỡng: ≥ +2.00'),
        ]
        for col, (field, label, detail) in zip(st.columns(4), flag_specs):
            v = r[field]
            if pd.isna(v):
                st_txt, st_col, st_bg, st_bd = '◌ Thiếu dữ liệu', '#64748B', '#F1F5F9', '#CBD5E1'
            elif float(v) == 1:
                st_txt, st_col, st_bg, st_bd = '▲ Vượt ngưỡng', '#DC2626', '#FEF2F2', '#FECACA'
            else:
                st_txt, st_col, st_bg, st_bd = '● Trong ngưỡng', '#059669', '#ECFDF5', '#A7F3D0'
            col.markdown(
                f'<div class="neo-flag-card" style="border-top:4px solid {st_col}">'
                f'<div style="font-size:0.78rem;font-weight:700;color:#334E68;margin-bottom:7px">{html.escape(label)}</div>'
                f'<span class="neo-mono" style="font-size:0.78rem;font-weight:700;padding:3px 9px;border-radius:999px;color:{st_col};background:{st_bg};border:1px solid {st_bd}">{st_txt}</span>'
                f'<div class="neo-mono" style="font-size:0.72rem;color:#64748B;margin-top:9px">{html.escape(detail)}</div>'
                f'</div>',
                unsafe_allow_html=True,
            )
        st.caption('Quy tắc kích hoạt: Z giá ≤ −2 kèm lợi suất snapshot âm (hoặc P10 lợi suất âm); Z khối lượng ≥ 2; OBI ≤ −0,6; Spread ≥ P90 toàn rổ.')

        t1, t2, t3 = st.tabs(['📈 Diễn biến nội phiên', '🕒 Lịch sử cảnh báo', '🏛 Hồ sơ rủi ro SSI'])
        with t1:
            pairs = [
                [('close_price', 'Giá khớp quan sát (VND)'), ('spread_pct', 'Spread nội phiên (%)')],
                [('price_z', 'Price Z-score'), ('volume_z', 'Volume Z-score')],
                [('obi', 'Order Book Imbalance (OBI)'), ('depth_3', 'Độ sâu sổ lệnh 3 mức (CP)')],
            ]
            for pair in pairs:
                for col, (field, title) in zip(st.columns(2), pair):
                    with col:
                        fig = go.Figure()
                        valid_s = h[field].dropna()
                        for idx_p, (_, part) in enumerate(h.groupby('trading_phase', sort=False)):
                            if field == 'depth_3':
                                fig.add_trace(
                                    go.Scatter(
                                        x=part.time,
                                        y=part[field],
                                        mode='lines',
                                        name=title,
                                        showlegend=False,
                                        connectgaps=False,
                                        line=dict(color='#0EA5E9', width=2.3, shape='linear'),
                                        fill='tozeroy',
                                        fillcolor='rgba(14, 165, 233, 0.12)',
                                    )
                                )
                            elif field == 'close_price' and not valid_s.empty:
                                base_y = float(valid_s.min()) - max(1.0, (float(valid_s.max()) - float(valid_s.min())) * 0.12)
                                fig.add_trace(
                                    go.Scatter(
                                        x=part.time,
                                        y=[base_y] * len(part),
                                        mode='lines',
                                        line=dict(width=0),
                                        showlegend=False,
                                        hoverinfo='skip',
                                    )
                                )
                                fig.add_trace(
                                    go.Scatter(
                                        x=part.time,
                                        y=part[field],
                                        mode='lines',
                                        name=title,
                                        showlegend=False,
                                        connectgaps=False,
                                        line=dict(color=OCEAN_PRIMARY, width=2.5, shape='linear'),
                                        fill='tonexty',
                                        fillcolor='rgba(2, 132, 199, 0.11)',
                                    )
                                )
                            else:
                                fig.add_trace(
                                    go.Scatter(
                                        x=part.time,
                                        y=part[field],
                                        mode='lines',
                                        name=title,
                                        showlegend=False,
                                        connectgaps=False,
                                        line=dict(color=OCEAN_PRIMARY, width=2.3, shape='linear'),
                                    )
                                )
                            if field == 'spread_pct':
                                fig.add_trace(
                                    go.Scatter(
                                        x=part.time,
                                        y=part.spread_p90,
                                        mode='lines',
                                        name='Ngưỡng P90',
                                        showlegend=(idx_p == 0),
                                        connectgaps=False,
                                        line=dict(dash='dash', color='#EA580C', width=1.7),
                                    )
                                )

                        if field == 'price_z':
                            y_low = min(-3.2, float(valid_s.min()) * 1.1) if not valid_s.empty else -3.5
                            fig.add_hrect(y0=y_low, y1=-2.0, fillcolor='rgba(220, 38, 38, 0.06)', line_width=0)
                            fig.add_hline(y=-2.0, line_dash='dash', line_color='#DC2626', line_width=1.5, annotation_text='Z = −2.0')
                        elif field == 'volume_z':
                            y_hi = max(3.2, float(valid_s.max()) * 1.1) if not valid_s.empty else 3.5
                            fig.add_hrect(y0=2.0, y1=y_hi, fillcolor='rgba(234, 88, 12, 0.06)', line_width=0)
                            fig.add_hline(y=2.0, line_dash='dash', line_color='#EA580C', line_width=1.5, annotation_text='Z = +2.0')
                        elif field == 'obi':
                            fig.add_hrect(y0=-1.05, y1=-0.6, fillcolor='rgba(220, 38, 38, 0.06)', line_width=0)
                            fig.add_hline(y=-0.6, line_dash='dash', line_color='#DC2626', line_width=1.5, annotation_text='OBI = −0.6')

                        fig.update_layout(title=title, xaxis_title='Giờ', yaxis_title=title)
                        chart(fig, height=315)

            book = pd.DataFrame(
                [
                    dict(
                        side=side,
                        level=f'Mức {i}',
                        volume=r[f'{key}_vol{i}'],
                        price=r[f'{key}_price{i}'],
                        label_txt=(
                            f"{fmt(r[f'{key}_vol{i}'], '', 0)} CP · {fmt(r[f'{key}_price{i}'], ' đ', 0)}"
                            if pd.notna(r[f'{key}_vol{i}'])
                            else ''
                        ),
                    )
                    for key, side in [('bid', 'Dư mua'), ('ask', 'Dư bán')]
                    for i in (1, 2, 3)
                ]
            )
            fig_book = px.bar(
                book,
                y='level',
                x='volume',
                color='side',
                orientation='h',
                barmode='group',
                text='label_txt',
                hover_data=['price'],
                color_discrete_map={'Dư mua': '#10B981', 'Dư bán': '#EF4444'},
                category_orders={'level': ['Mức 1', 'Mức 2', 'Mức 3']},
                labels={'level': 'Mức giá', 'volume': 'Khối lượng (CP)', 'side': 'Phía lệnh'},
                title='Độ sâu sổ lệnh 3 mức giá (Order Book Depth)',
            )
            fig_book.update_traces(textposition='outside', cliponaxis=False, textfont=dict(family='JetBrains Mono, monospace', size=11, color='#1E3A5F'))
            chart(fig_book, height=320, subtitle='So sánh trực tiếp khối lượng và mức giá chào Dư mua / Dư bán')

        with t2:
            fig_tl = px.scatter(
                h,
                x='time',
                y='risk_level',
                color='risk_level',
                color_discrete_map=COLORS,
                category_orders={'risk_level': LEVELS},
                labels={'time': 'Giờ quan sát', 'risk_level': 'Mức rủi ro'},
                title='Timeline phân loại cảnh báo nội phiên',
            )
            fig_tl.update_traces(marker=dict(size=11, symbol='diamond', line=dict(width=1.5, color='#FFFFFF')))
            chart(fig_tl, height=310, subtitle='Trạng thái phân loại rủi ro tại từng mốc snapshot LO trong ngày')
            e = load('alert_episodes')
            section_header('Các đợt cảnh báo (Episodes) trong dữ liệu toàn mẫu', 'EPISODE LOG')
            st.caption('Bảng hậu kiểm: có thể bao gồm thông tin kết thúc đợt được xác nhận sau snapshot đang xem.')
            if not e.empty:
                table(e[e.symbol.eq(symbol) & e.trading_date.eq(day) & times(e.end_at).le(stamp)])

        with t3:
            hist = load('historical_risk_metrics')
            section_header('Hồ sơ rủi ro lịch sử SSI — Độc lập với cảnh báo nội phiên NEO', 'SSI DAILY BENCHMARK')
            if not hist.empty:
                z = hist[hist.symbol.eq(symbol)].copy()
                st.caption(
                    'Hồ sơ SSI tính trên chuỗi giá đóng cửa ngày tại ngày chốt riêng (có thể muộn hơn snapshot đang xem); không dùng để kích hoạt cảnh báo NEO. Giá điều chỉnh chưa xác minh; Rf theo cấu hình.'
                )
                for k in ['annual_return', 'annual_volatility', 'max_drawdown', 'var_95', 'cvar_95', 'annual_rf']:
                    z[k] = z[k] * 100
                table(
                    z,
                    [
                        'window', 'window_end', 'return_observations', 'annual_return',
                        'annual_volatility', 'beta', 'r_squared', 'sharpe',
                        'max_drawdown', 'var_95', 'cvar_95', 'correlation', 'annual_rf',
                    ],
                )
                st.caption('Lợi suất năm, biến động năm, MDD, VaR, CVaR và Rf được hiển thị theo đơn vị %.')
                fig_hist = px.bar(
                    z,
                    x='window',
                    y=['annual_volatility', 'max_drawdown', 'var_95', 'cvar_95'],
                    barmode='group',
                    color_discrete_sequence=[OCEAN_PRIMARY, '#1D4ED8', '#EA580C', '#DC2626'],
                    labels={'window': 'Khung phân tích', 'value': 'Mức độ (%)', 'variable': 'Chỉ báo rủi ro'},
                    title='So sánh các thước đo rủi ro lịch sử theo khung thời gian (%)',
                )
                fig_hist.update_layout(bargap=0.28)
                chart(fig_hist, subtitle='Đơn vị đều là %, nhưng biến động năm, MDD trong khung mẫu và VaR/CVaR một ngày không cùng chân trời đo lường; không so sánh trực tiếp độ lớn giữa các chỉ báo.')

    st.markdown('<div style="height:12px"></div>', unsafe_allow_html=True)
    with st.expander('🔬 Kiểm chứng thực nghiệm toàn mẫu (Dữ liệu tổng hợp toàn mẫu — không giới hạn tại snapshot đang xem)'):
        v = load('validation_sensitivity')
        p = load('validation_persistence')
        f = load('validation_forward_summary')
        if not v.empty:
            fig_sens = px.bar(
                v[v.trading_date.eq('ALL')],
                x='scenario',
                y=['warning', 'high'],
                barmode='group',
                color_discrete_map={'warning': COLORS['WARNING'], 'high': COLORS['HIGH']},
                labels={'scenario': 'Kịch bản tham số', 'value': 'Số quan sát', 'variable': 'Mức cảnh báo'},
                title='Phân tích độ nhạy ngưỡng cảnh báo (Toàn mẫu)',
            )
            fig_sens.update_layout(bargap=0.3)
            chart(fig_sens, subtitle='Số lượng cảnh báo phát sinh khi dịch chuyển tham số ngưỡng kiểm định')
        if not p.empty:
            table(p)
        if not f.empty:
            f = f[f.trading_date.eq('ALL')].copy()
            f['loss_rate_pct'] = 100 * f.loss_ge_05pct_rate
            fig_fwd = px.line(
                f,
                x='horizon_minutes',
                y='loss_rate_pct',
                color='risk_level',
                color_discrete_map=COLORS,
                markers=True,
                line_shape='linear',
                labels={'horizon_minutes': 'Khung đánh giá sau cảnh báo (phút)', 'loss_rate_pct': 'Tỷ lệ giảm ≥0,5% (%)', 'risk_level': 'Mức rủi ro'},
                title='Tỷ lệ lợi suất giảm ≥0,5% sau thời điểm phát sinh cảnh báo (%)',
            )
            fig_fwd.update_traces(line=dict(width=2.5), marker=dict(size=8, line=dict(width=1.5, color='#FFFFFF')))
            chart(fig_fwd, subtitle='Thống kê mô tả hậu kiểm theo các khung 1, 3, 5 và 10 phút sau snapshot')
            table(f.drop(columns=['loss_rate_pct']))
        st.caption('Lưu ý phương pháp: Các quan sát có tính chất chồng lấn (overlapping) và cỡ mẫu ngắn; kết quả chỉ mang tính mô tả hậu kiểm, không chứng minh năng lực dự báo ngoài mẫu.')


if __name__ == '__main__':
    main()

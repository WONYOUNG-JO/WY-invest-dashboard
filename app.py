import os
import streamlit as st
import yfinance as yf
import pandas as pd
import requests
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from zoneinfo import ZoneInfo

st.set_page_config(page_title="Investment Dashboard (created by WY)", layout="wide")

# ==================== PC / 모바일 보기 모드 상태 초기화 (?mode=mobile 지원) ====================
def _get_initial_mode():
    try:
        raw = st.query_params.get("mode", "pc")
        if isinstance(raw, list):
            raw = raw[0] if raw else "pc"
        return "mobile" if str(raw).lower() == "mobile" else "pc"
    except Exception:
        return "pc"

if "view_mode" not in st.session_state:
    st.session_state["view_mode"] = _get_initial_mode()

MODE_LABELS = {"pc": "🖥️ PC", "mobile": "📱 모바일"}
MODE_KEYS = {v: k for k, v in MODE_LABELS.items()}

def _on_mode_change():
    picked_label = st.session_state.get("view_mode_radio", "🖥️ PC")
    picked_mode = MODE_KEYS.get(picked_label, "pc")
    st.session_state["view_mode"] = picked_mode
    try:
        st.query_params["mode"] = picked_mode
    except Exception:
        pass

is_mobile = st.session_state["view_mode"] == "mobile"

# 모드 전환 시에도 선택 항목 유지용 공유 상태 초기화
if "state_liq_period" not in st.session_state:
    st.session_state["state_liq_period"] = "3년"
if "state_liq_chart_mode" not in st.session_state:
    st.session_state["state_liq_chart_mode"] = "하이일드 스프레드 vs M2 YoY"
if "state_stock_name" not in st.session_state:
    st.session_state["state_stock_name"] = "삼성전자"
if "state_chart_interval" not in st.session_state:
    st.session_state["state_chart_interval"] = "일봉"
if "state_chart_period" not in st.session_state:
    st.session_state["state_chart_period"] = "1y"
if "state_fin_mode" not in st.session_state:
    st.session_state["state_fin_mode"] = "연간"

def _sync_state(widget_key, state_key):
    st.session_state[state_key] = st.session_state[widget_key]

# ==================== 기본 CSS (PC/모바일 공통 라이트 톤 보강) ====================
st.markdown(
    """
    <style>
    :root, body, .stApp {
        color-scheme: light !important;
    }

    /* 안 2: 언더라인 리포트형 상단 탭 디자인 (3개 탭 동일 가로 크기 + 중앙 정렬) */
    div[data-testid="stTabs"] [data-baseweb="tab-list"] {
        display: flex !important;
        width: 100% !important;
        gap: 16px !important;
        background-color: transparent !important;
        border-bottom: 1.5px solid #CBD5E1 !important;
        padding: 0px !important;
        margin-bottom: 16px !important;
    }
    div[data-testid="stTabs"] [data-baseweb="tab"] {
        flex: 1 1 0px !important;
        justify-content: center !important;
        height: 46px !important;
        padding: 0px 12px 8px 12px !important;
        background-color: transparent !important;
        border: none !important;
        border-bottom: 3.5px solid transparent !important;
        color: #64748B !important;
        font-size: 16px !important;
        font-weight: 600 !important;
        letter-spacing: -0.2px !important;
        transition: all 0.15s ease !important;
    }
    div[data-testid="stTabs"] [data-baseweb="tab"]:hover {
        color: #1B365D !important;
        border-bottom: 3.5px solid #CBD5E1 !important;
    }
    div[data-testid="stTabs"] [aria-selected="true"] {
        color: #1B365D !important;
        font-weight: 800 !important;
        border-bottom: 3.5px solid #1B365D !important;
    }
    div[data-testid="stTabs"] [data-baseweb="tab-highlight"],
    div[data-testid="stTabs"] [data-baseweb="tab-border"],
    [data-baseweb="tab-highlight"] {
        display: none !important;
        height: 0px !important;
        background-color: transparent !important;
    }

    /* 큰 그룹 프레임 (국내/미국/코인·금/글로벌 유동성) */
    div[class*="st-key-group_kr"],
    div[class*="st-key-group_us"],
    div[class*="st-key-group_alt"],
    div[class*="st-key-group_liq"] {
        border: 1.5px solid #CBD5E1 !important;
        border-radius: 16px !important;
        padding: 18px 20px 14px 20px !important;
        background-color: #F8FAFC !important;
        margin-bottom: 18px !important;
    }
    div[class*="st-key-kr_box"],
    div[class*="st-key-us_box"],
    div[class*="st-key-alt_box"],
    div[class*="st-key-liq_box"] {
        border: 1px solid #E2E8F0 !important;
        border-radius: 12px !important;
        background-color: #FFFFFF !important;
        box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04) !important;
        transition: transform 0.15s ease, box-shadow 0.15s ease;
    }
    div[class*="st-key-liq_box"] {
        padding: 14px 16px !important;
    }
    div[class*="st-key-liq_box"] [data-testid="stVerticalBlock"] {
        gap: 0.45rem !important;
    }
    div[class*="st-key-liq_box"] [data-testid="stMetricValue"] {
        font-size: 21px !important;
    }
    /* 탭 3 컴팩트 지표 카드 */
    div[class*="st-key-stk_metric"] {
        border: 1px solid #E2E8F0 !important;
        border-radius: 10px !important;
        background-color: #FFFFFF !important;
        padding: 6px 10px !important;
        box-shadow: 0 1px 4px rgba(15, 23, 42, 0.04) !important;
    }
    div[class*="st-key-stk_metric"] [data-testid="stMetricValue"] {
        font-size: 19px !important;
    }
    div[class*="st-key-stk_metric"] [data-testid="stMetricLabel"] {
        font-size: 12px !important;
    }
    /* 탭 3 하단 컨센서스 / 재무제표 통합 컨테이너 박스 */
    div[class*="st-key-sub_card_box"] {
        border: 1px solid #CBD5E1 !important;
        border-radius: 14px !important;
        background-color: #FFFFFF !important;
        padding: 14px 16px !important;
        box-shadow: 0 2px 10px rgba(15, 23, 42, 0.04) !important;
    }
    div[class*="st-key-sub_card_box"] [data-testid="stMetricValue"] {
        font-size: 18px !important;
    }
    div[class*="st-key-kr_box"]:hover,
    div[class*="st-key-us_box"]:hover,
    div[class*="st-key-alt_box"]:hover,
    div[class*="st-key-liq_box"]:hover {
        transform: translateY(-2px);
        box-shadow: 0 6px 16px rgba(15, 23, 42, 0.08) !important;
    }
    .pill-badge {
        display: inline-block;
        padding: 5px 14px;
        border-radius: 999px;
        font-size: 14px;
        font-weight: 700;
        margin-bottom: 12px;
        letter-spacing: -0.2px;
    }
    .pill-kr { background-color: #1B365D; color: #FFFFFF; }
    .pill-us { background-color: #0F766E; color: #FFFFFF; }
    .pill-alt { background-color: #B45309; color: #FFFFFF; }
    .pill-liq { background-color: #3730A3; color: #FFFFFF; }

    /* WY 코멘트 메모 박스 */
    .wy-comment-box {
        background-color: #F8FAFC;
        border: 1px solid #E2E8F0;
        border-left: 4px solid #1B365D;
        border-radius: 10px;
        padding: 14px 18px;
        margin: 10px 0 16px 0;
        color: #334155;
        font-size: 14px;
        line-height: 1.65;
    }
    .wy-comment-title {
        font-weight: 700;
        color: #1B365D;
        font-size: 13px;
        margin-bottom: 4px;
        letter-spacing: -0.1px;
    }
    .wy-comment-date {
        font-size: 11px;
        font-weight: 400;
        color: #64748B;
        margin-left: 6px;
    }

    /* 강화된 커스텀 ETF / 재무제표 / 리포트 테이블 스타일 */
    .etf-table-wrap {
        width: 100%;
        overflow-x: auto;
        border-radius: 10px;
        border: 1px solid #CBD5E1;
        box-shadow: 0 2px 8px rgba(15, 23, 42, 0.03);
        background-color: #FFFFFF;
        margin-top: 6px;
    }
    table.etf-table {
        width: 100%;
        border-collapse: collapse;
        font-size: 13px;
        font-variant-numeric: tabular-nums;
    }
    table.etf-table thead th {
        background-color: #1B365D;
        color: #FFFFFF;
        font-weight: 600;
        padding: 9px 10px;
        text-align: center;
        vertical-align: middle;
        border-bottom: 2px solid #0F172A;
        white-space: nowrap;
        letter-spacing: -0.2px;
    }
    table.etf-table thead tr:first-child th:first-child {
        text-align: left;
        padding-left: 12px;
    }
    /* 2단 병합 헤더(수익률 그룹) 전용 스타일 - 상단과 동일한 배경색(#1B365D) 통일 */
    table.etf-table thead th.th-group {
        padding: 6px 10px;
        background-color: #1B365D;
        border-bottom: 1px solid rgba(255, 255, 255, 0.25);
        border-left: 1px solid rgba(255, 255, 255, 0.18);
        border-right: 1px solid rgba(255, 255, 255, 0.18);
        font-size: 13px;
        letter-spacing: 0.2px;
    }
    table.etf-table thead th.th-sub {
        padding: 5px 8px;
        font-size: 12px;
        font-weight: 500;
        background-color: #1B365D;
        border-left: 1px solid rgba(255, 255, 255, 0.18);
    }
    table.etf-table thead th.th-sub:last-child {
        border-right: 1px solid rgba(255, 255, 255, 0.18);
    }
    table.etf-table tbody tr {
        border-bottom: 1px solid #F1F5F9;
        transition: background-color 0.12s ease;
    }
    table.etf-table tbody tr:nth-child(even) {
        background-color: #F8FAFC;
    }
    table.etf-table tbody tr:hover {
        background-color: #EFF6FF;
    }
    table.etf-table tbody td {
        padding: 8px 10px;
        text-align: center;
        vertical-align: middle;
        white-space: nowrap;
        color: #1E293B;
    }
    table.etf-table tbody td.col-name {
        text-align: left;
        padding-left: 12px;
        font-weight: 600;
        color: #0F172A;
    }
    table.etf-table tbody td.col-code {
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Noto Sans KR", sans-serif;
        font-size: 12.5px;
        font-weight: 500;
        color: #475569;
        letter-spacing: 0.2px;
    }
    table.etf-table tbody td.col-price {
        text-align: right;
        padding-right: 12px;
        font-weight: 600;
        color: #0F172A;
    }

    /* 애널리스트 리포트 전용 컴팩트 셀 & 링크 스타일 */
    table.rep-table thead th {
        padding: 8px 6px !important;
        font-size: 12px !important;
    }
    table.rep-table tbody td {
        padding: 7px 6px !important;
    }
    .rep-date {
        font-size: 11.5px;
        color: #64748B;
    }
    .rep-broker {
        font-size: 11.5px;
        font-weight: 600;
        color: #1B365D;
    }
    .rep-link {
        font-size: 12px;
        color: #1E293B !important;
        text-decoration: none !important;
        font-weight: 500;
    }
    .rep-link:hover {
        color: #2563EB !important;
        text-decoration: underline !important;
    }

    .ret-badge {
        display: inline-block;
        min-width: 64px;
        padding: 2px 7px;
        border-radius: 6px;
        font-weight: 600;
        font-size: 12.5px;
    }
    .ret-up { background-color: #FEF2F2; color: #DC2626; }
    .ret-down { background-color: #EFF6FF; color: #2563EB; }
    .ret-flat { background-color: #F1F5F9; color: #475569; }
    .ret-na { color: #94A3B8; font-weight: 400; }

    .hold-dot {
        display: inline-block;
        width: 22px;
        height: 22px;
        border-radius: 6px;
        vertical-align: middle;
    }
    .hold-high { background-color: #16A34A; }   /* 10% 이상: 녹색 */
    .hold-mid  { background-color: #FACC15; }   /* 5% 이상: 노랑 */
    .hold-low  { background-color: #FB923C; }   /* 5% 미만: 주황 */

    .sub-card-title {
        font-size: 14px;
        font-weight: 700;
        color: #1B365D;
        margin-bottom: 6px;
        display: flex;
        align-items: center;
        gap: 6px;
    }
    .sub-card-note {
        font-size: 11px;
        font-weight: 400;
        color: #64748B;
    }
    .target-bar-bg {
        position: relative;
        height: 10px;
        background: linear-gradient(90deg, #93C5FD 0%, #CBD5E1 50%, #FCA5A5 100%);
        border-radius: 999px;
        margin: 12px 0 6px 0;
    }
    .target-marker {
        position: absolute;
        top: -5px;
        width: 4px;
        height: 20px;
        border-radius: 2px;
        transform: translateX(-50%);
    }

    /* 모드 스위치 컴팩트 정렬 */
    div[class*="st-key-mode_switch_box"] div[role="radiogroup"] {
        gap: 0.6rem !important;
        justify-content: flex-end !important;
    }
    div[class*="st-key-mode_switch_box"] label {
        background-color: #F1F5F9 !important;
        border: 1px solid #CBD5E1 !important;
        border-radius: 999px !important;
        padding: 4px 12px !important;
        margin: 0 !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ==================== 모바일 전용 CSS 오버라이드 ====================
if is_mobile:
    st.markdown(
        """
        <style>
        .block-container {
            padding-left: 0.65rem !important;
            padding-right: 0.65rem !important;
            padding-top: 1.6rem !important;
            padding-bottom: 1.5rem !important;
        }
        div[class*="st-key-mode_switch_box"] div[role="radiogroup"] {
            justify-content: flex-start !important;
        }
        /* 모바일 상단 탭 축소 및 한 줄 유지 */
        div[data-testid="stTabs"] [data-baseweb="tab-list"] {
            gap: 4px !important;
            margin-bottom: 12px !important;
        }
        div[data-testid="stTabs"] [data-baseweb="tab"] {
            height: 40px !important;
            padding: 0px 4px 6px 4px !important;
            font-size: 13px !important;
            white-space: nowrap !important;
        }
        /* 그룹 박스 여백 축소 */
        div[class*="st-key-group_kr"],
        div[class*="st-key-group_us"],
        div[class*="st-key-group_alt"],
        div[class*="st-key-group_liq"] {
            padding: 12px 10px 10px 10px !important;
            border-radius: 14px !important;
            margin-bottom: 12px !important;
        }
        .pill-badge {
            font-size: 12.5px !important;
            padding: 4px 11px !important;
            margin-bottom: 8px !important;
        }
        /* 모바일 2열 고정 그리드 (Streamlit 기본 세로 적층 방지) */
        div[class*="st-key-mob_2col"] div[data-testid="stHorizontalBlock"] {
            display: flex !important;
            flex-direction: row !important;
            flex-wrap: nowrap !important;
            gap: 8px !important;
        }
        div[class*="st-key-mob_2col"] div[data-testid="stColumn"],
        div[class*="st-key-mob_2col"] div[data-testid="column"] {
            flex: 1 1 0px !important;
            min-width: 0px !important;
            width: calc(50% - 4px) !important;
        }
        /* 모바일 3열 고정 그리드 (컨센서스 상단 요약용) */
        div[class*="st-key-mob_3col"] div[data-testid="stHorizontalBlock"] {
            display: flex !important;
            flex-direction: row !important;
            flex-wrap: nowrap !important;
            gap: 6px !important;
        }
        div[class*="st-key-mob_3col"] div[data-testid="stColumn"],
        div[class*="st-key-mob_3col"] div[data-testid="column"] {
            flex: 1 1 0px !important;
            min-width: 0px !important;
            width: calc(33.33% - 4px) !important;
        }
        div[class*="st-key-mob_3col"] [data-testid="stMetricValue"] {
            font-size: 14.5px !important;
        }
        div[class*="st-key-mob_3col"] [data-testid="stMetricLabel"] {
            font-size: 11px !important;
        }
        div[class*="st-key-mob_3col"] [data-testid="stMetricDelta"] {
            font-size: 11px !important;
        }
        /* 비율 유지형 가로 행 (타임스탬프/새로고침, 재무제표 제목/라디오) */
        div[class*="st-key-mob_row"] div[data-testid="stHorizontalBlock"] {
            display: flex !important;
            flex-direction: row !important;
            flex-wrap: nowrap !important;
            align-items: center !important;
            gap: 8px !important;
        }
        div[class*="st-key-mob_row"] div[data-testid="stColumn"],
        div[class*="st-key-mob_row"] div[data-testid="column"] {
            min-width: 0px !important;
        }
        /* 모바일 카드 폰트 및 패딩 */
        div[class*="st-key-kr_box"],
        div[class*="st-key-us_box"],
        div[class*="st-key-alt_box"],
        div[class*="st-key-liq_box"] {
            padding: 10px 11px !important;
            border-radius: 10px !important;
        }
        div[class*="st-key-kr_box"] [data-testid="stVerticalBlock"],
        div[class*="st-key-us_box"] [data-testid="stVerticalBlock"],
        div[class*="st-key-alt_box"] [data-testid="stVerticalBlock"],
        div[class*="st-key-liq_box"] [data-testid="stVerticalBlock"],
        div[class*="st-key-stk_metric"] [data-testid="stVerticalBlock"] {
            gap: 0.25rem !important;
        }
        div[class*="st-key-kr_box"] [data-testid="stMetricValue"],
        div[class*="st-key-us_box"] [data-testid="stMetricValue"],
        div[class*="st-key-alt_box"] [data-testid="stMetricValue"],
        div[class*="st-key-liq_box"] [data-testid="stMetricValue"] {
            font-size: 17.5px !important;
            line-height: 1.25 !important;
        }
        div[class*="st-key-kr_box"] [data-testid="stMetricLabel"],
        div[class*="st-key-us_box"] [data-testid="stMetricLabel"],
        div[class*="st-key-alt_box"] [data-testid="stMetricLabel"],
        div[class*="st-key-liq_box"] [data-testid="stMetricLabel"] {
            font-size: 11.5px !important;
        }
        div[class*="st-key-kr_box"] [data-testid="stMetricDelta"],
        div[class*="st-key-us_box"] [data-testid="stMetricDelta"],
        div[class*="st-key-alt_box"] [data-testid="stMetricDelta"],
        div[class*="st-key-liq_box"] [data-testid="stMetricDelta"] {
            font-size: 11.5px !important;
        }
        div[class*="st-key-kr_box"] [data-testid="stCaptionContainer"],
        div[class*="st-key-us_box"] [data-testid="stCaptionContainer"],
        div[class*="st-key-alt_box"] [data-testid="stCaptionContainer"],
        div[class*="st-key-liq_box"] [data-testid="stCaptionContainer"] {
            font-size: 10.5px !important;
            line-height: 1.3 !important;
        }
        div[class*="st-key-stk_metric"] {
            padding: 8px 10px !important;
        }
        div[class*="st-key-stk_metric"] [data-testid="stMetricValue"] {
            font-size: 16.5px !important;
        }
        div[class*="st-key-stk_metric"] [data-testid="stMetricLabel"] {
            font-size: 11px !important;
        }
        div[class*="st-key-stk_metric"] [data-testid="stMetricDelta"] {
            font-size: 10.5px !important;
        }
        div[class*="st-key-sub_card_box"] {
            padding: 12px 10px !important;
            margin-bottom: 10px !important;
        }
        .wy-comment-box {
            font-size: 12.5px !important;
            padding: 10px 12px !important;
            margin: 4px 0 6px 0 !important;
        }
        /* 모바일 관심 ETF 압축 테이블 (종목명·현재가·전일·1M·6M·보유) */
        table.etf-mob-table {
            font-size: 11px !important;
        }
        table.etf-mob-table thead th {
            padding: 6px 3px !important;
            font-size: 11px !important;
        }
        table.etf-mob-table thead th.th-group {
            padding: 4px 4px !important;
            font-size: 11px !important;
        }
        table.etf-mob-table thead th.th-sub {
            padding: 4px 3px !important;
            font-size: 10.5px !important;
        }
        table.etf-mob-table thead tr:first-child th:first-child {
            padding-left: 7px !important;
        }
        table.etf-mob-table tbody td {
            padding: 6px 3px !important;
        }
        table.etf-mob-table tbody td.col-name {
            padding-left: 7px !important;
            white-space: normal !important;
            line-height: 1.25 !important;
            min-width: 96px !important;
            max-width: 118px !important;
            word-break: keep-all !important;
            font-size: 11px !important;
        }
        table.etf-mob-table tbody td.col-price {
            padding-right: 4px !important;
            font-size: 11px !important;
        }
        table.etf-mob-table .ret-badge {
            min-width: 46px !important;
            padding: 2px 3px !important;
            font-size: 10.5px !important;
        }
        table.etf-mob-table .hold-dot {
            width: 15px !important;
            height: 15px !important;
            border-radius: 4px !important;
        }
        /* 모바일 재무제표 4열 압축 테이블 */
        table.fin-mob-table {
            font-size: 10.5px !important;
        }
        table.fin-mob-table thead th {
            padding: 6px 3px !important;
            font-size: 10.5px !important;
        }
        table.fin-mob-table thead tr:first-child th:first-child {
            padding-left: 6px !important;
        }
        table.fin-mob-table tbody td {
            padding: 6px 3px !important;
        }
        table.fin-mob-table tbody td.col-name {
            padding-left: 6px !important;
            font-size: 10.5px !important;
        }
        /* 모바일 리포트 테이블 */
        table.rep-mob-table thead th {
            padding: 6px 4px !important;
            font-size: 10.5px !important;
        }
        table.rep-mob-table tbody td {
            padding: 6px 4px !important;
            font-size: 10.5px !important;
        }
        table.rep-mob-table .rep-date,
        table.rep-mob-table .rep-broker,
        table.rep-mob-table .rep-link {
            font-size: 10.5px !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

# ==================== [탭 2] 관심 ETF list (퇴직연금 포트폴리오) ====================
WATCHLIST_ETFS = [
    ("TIGER 미국달러단기채권액티브", "329750.KS", 15),
    ("ACE 미국30년국채액티브", "453850.KS", 15),
    ("PLUS 자사주매입고배당주", "0098N0.KS", 3),
    ("TIGER 지주회사", "307520.KS", 3),
    ("TIGER 기술이전바이오액티브", "0015B0.KS", 1),
    ("KODEX 삼성그룹", "102780.KS", 1),
    ("PLUS AI반도체소부장액티브", "445290.KS", 1),
    ("TIGER 반도체TOP10", "396500.KS", 1),
    ("TIGER 코리아휴머노이드로봇산업", "0148J0.KS", 1),
    ("TIGER 미국테크TOP10 INDXX", "381170.KS", 1),
    ("KODEX 미국우주항공", "446720.KS", 1),
    ("TIGER 미국S&P500배당귀족", "429000.KS", 1),
    ("ACE KRX금현물", "411060.KS", 1),
    ("PLUS 고배당주채권혼합", "251600.KS", 1),
]

# ==================== [탭 3] 관심종목 (개인투자) 8종 ====================
WATCHLIST_STOCKS = {
    "삼성전자": "005930.KS",
    "삼성전자우": "005935.KS",
    "경방": "000050.KS",
    "SK텔레콤": "017670.KS",
    "LS": "006260.KS",
    "셀트리온": "068270.KS",
    "현대위아": "011210.KS",
    "삼성전기": "009150.KS",
}

# WY 코멘트 및 업데이트 날짜
WY_COMMENT_DATE = "updated on 28th Dec"
WY_COMMENT = (
    "현재는 단기채권, 장기채권 그리고 현금 위주로 퇴직연금을 구성하고 있고, "
    "상법개정으로 인한 수혜주의 ETF (자사주매입고배당주와 지주회사 ETF)만 아주 약간 높은 금액을(2~3%) 구성하고 있으며, "
    "반도체와 로봇을 포함한 기술 중심의 ETF는 최소 금액의 비중 (거의 없음) 만 보유하고 지켜보고 있습니다. "
    "2027년 초 시장의 조정으로 인해 채권 금리가 조정되고 유동성이 늘어나는 추세를 보고 다시 기술 중심의 ETF를 공격적으로 매수할 예정입니다. "
    "그리고 순환매를 생각하여 다른 ETF를 지켜보고 있으며, 추가로 관심 ETF 발견 시, 업데이트 할 예정입니다."
)

# ==================== 상단 제목 + PC/모바일 전환 스위치 ====================
mode_idx = 1 if is_mobile else 0
if is_mobile:
    st.markdown(
        "<h1 style='font-size:1.38rem; margin:0 0 0.25rem 0;'>📈 Investment Dashboard "
        "<span style='font-size:0.6em; font-weight:400; color:#64748B;'>(by WY)</span></h1>",
        unsafe_allow_html=True,
    )
    with st.container(key="mode_switch_box"):
        st.radio(
            "보기 모드",
            ["🖥️ PC", "📱 모바일"],
            index=mode_idx,
            horizontal=True,
            label_visibility="collapsed",
            key="view_mode_radio",
            on_change=_on_mode_change,
        )
    st.caption("5분마다 자동 업데이트 · `?mode=mobile` 북마크 지원")
else:
    title_l, title_r = st.columns([3.7, 1.1], vertical_alignment="center")
    with title_l:
        st.markdown(
            "<h1 style='margin-bottom: 0.2rem;'>📈 Investment Dashboard "
            "<span style='font-size: 0.45em; font-weight: 400; color: #64748B;'>(created by WY)</span></h1>",
            unsafe_allow_html=True,
        )
    with title_r:
        with st.container(key="mode_switch_box"):
            st.radio(
                "보기 모드",
                ["🖥️ PC", "📱 모바일"],
                index=mode_idx,
                horizontal=True,
                label_visibility="collapsed",
                key="view_mode_radio",
                on_change=_on_mode_change,
            )
    st.write("상단 3개 탭을 눌러 화면을 전환할 수 있습니다. 데이터는 **5분마다 자동으로** 업데이트됩니다.")

# ==================== 공용 유틸 함수 ====================
def colorize_supply(val_str):
    text = f"{val_str}억" if val_str not in ("-", "로딩 실패") else val_str
    if val_str.startswith("+"):
        return f"<span style='color:#0055FF; font-weight:600;'>{text}</span>"
    elif val_str.startswith("-"):
        return f"<span style='color:#E53935; font-weight:600;'>{text}</span>"
    return f"<span style='color:#666666;'>{text}</span>"

@st.cache_data(ttl=240, show_spinner=False)
def get_krx_investor(market_code="KOSPI"):
    url = f"https://m.stock.naver.com/api/index/{market_code}/trend"
    headers = {"User-Agent": "Mozilla/5.0"}
    try:
        res = requests.get(url, headers=headers, timeout=5)
        res.raise_for_status()
        data = res.json()
        foreign = str(data.get("foreignValue", "-")).strip()
        inst = str(data.get("institutionalValue", "-")).strip()
        return colorize_supply(foreign), colorize_supply(inst)
    except Exception:
        return colorize_supply("로딩 실패"), colorize_supply("로딩 실패")

@st.cache_data(ttl=240, show_spinner=False)
def fetch_price(symbol):
    try:
        ticker = yf.Ticker(symbol)
        hist = ticker.history(period="5d")
        if len(hist) >= 2:
            last = float(hist["Close"].iloc[-1])
            prev = getattr(ticker.fast_info, "previous_close", None)
            if prev is None or prev == 0 or prev == last:
                prev = float(hist["Close"].iloc[-2])
            diff = last - prev
            pct = (diff / prev) * 100
            return last, diff, pct
    except Exception:
        pass
    return None, None, None

# 안전한 날짜 필터링 헬퍼 (빈 Series / RangeIndex 비교 TypeError 방지)
def filter_since(s, cutoff_dt):
    empty_s = pd.Series(dtype=float, index=pd.DatetimeIndex([]))
    if s is None or s.empty or not isinstance(s.index, pd.DatetimeIndex):
        return empty_s
    return s[s.index >= cutoff_dt]

# Streamlit Secrets(또는 환경변수)에서 FRED API 키 안전하게 읽기
def get_fred_api_key():
    try:
        key = st.secrets.get("FRED_API_KEY", "")
        if key:
            return str(key).strip().strip('"').strip("'")
    except Exception:
        pass
    env_key = os.environ.get("FRED_API_KEY", "")
    return env_key.strip().strip('"').strip("'") if env_key else ""

# FRED 공식 JSON API 단일 시리즈 조회
def fetch_fred_series_json(series_id, api_key, start_date="2019-01-01", timeout=6):
    empty_s = pd.Series(dtype=float, index=pd.DatetimeIndex([]))
    if not api_key:
        return empty_s, "API 키 미설정"
    url = "https://api.stlouisfed.org/fred/series/observations"
    params = {
        "series_id": series_id,
        "api_key": api_key,
        "file_type": "json",
        "observation_start": start_date,
    }
    try:
        res = requests.get(url, params=params, timeout=timeout)
        if res.status_code != 200:
            err_msg = f"HTTP {res.status_code}"
            try:
                body = res.json()
                if body.get("error_message"):
                    msg = str(body["error_message"]).replace(api_key, "***")
                    err_msg = f"HTTP {res.status_code}: {msg[:60]}"
            except Exception:
                pass
            return empty_s, err_msg
        data = res.json()
        obs = data.get("observations") or []
        rows = []
        for item in obs:
            val_str = str(item.get("value", "")).strip()
            dt_str = str(item.get("date", "")).strip()
            if val_str and val_str != "." and dt_str:
                try:
                    rows.append((pd.to_datetime(dt_str), float(val_str)))
                except Exception:
                    continue
        if not rows:
            return empty_s, "관측치 없음"
        idx, vals = zip(*rows)
        s = pd.Series(vals, index=pd.DatetimeIndex(idx)).sort_index()
        s = s[~s.index.duplicated(keep="last")]
        return s, None
    except requests.exceptions.Timeout:
        return empty_s, "시간 초과"
    except Exception as e:
        return empty_s, str(e).replace(api_key, "***")[:50]

# FRED 8개 시리즈 + S&P 500 병렬 일괄 조회 (30분 캐싱)
@st.cache_data(ttl=1800, show_spinner=False)
def _load_liquidity_data_cached(api_key):
    empty_s = pd.Series(dtype=float, index=pd.DatetimeIndex([]))
    series_map = {
        "walcl": ("WALCL", "2019-01-01"),            # 연준 총자산 (백만 달러, 주간)
        "tga": ("WTREGEN", "2019-01-01"),            # 재무부 일반계정 (백만 달러, 주간)
        "rrp": ("RRPONTSYD", "2019-01-01"),          # 역레포 (십억 달러, 일간)
        "m2": ("M2SL", "2019-01-01"),                # 미국 M2 (십억 달러, 월간)
        "m1": ("M1SL", "2019-01-01"),                # 미국 M1 (십억 달러, 월간)
        "hy": ("BAMLH0A0HYM2", "2019-01-01"),        # 하이일드 스프레드 (%, 일간)
        "nfci": ("NFCI", "2019-01-01"),              # 시카고 연은 금융환경지수 (주간)
        "kr10y": ("IRLTLT01KRM156N", "2024-01-01"),  # 한국 10년물 국채금리 (%, 월간)
    }

    def _fetch_sp500():
        try:
            s = yf.Ticker("^GSPC").history(period="6y", interval="1d")["Close"].dropna()
            if s.index.tz is not None:
                s.index = s.index.tz_localize(None)
            return s
        except Exception:
            return empty_s

    raw = {}
    errors = {}
    with ThreadPoolExecutor(max_workers=9) as ex:
        futs = {
            k: ex.submit(fetch_fred_series_json, sid, api_key, start)
            for k, (sid, start) in series_map.items()
        }
        sp_fut = ex.submit(_fetch_sp500)
        for k, fut in futs.items():
            s, err = fut.result()
            raw[k] = s
            if err:
                errors[k] = err
        sp500_hist = sp_fut.result()

    walcl = raw.get("walcl", empty_s)
    tga = raw.get("tga", empty_s)
    rrp = raw.get("rrp", empty_s)
    m2 = raw.get("m2", empty_s)
    m1 = raw.get("m1", empty_s)

    # 연준 순유동성 ($T) = (WALCL - TGA) / 1e6 - RRP / 1e3
    net_liq = empty_s
    if not walcl.empty and not tga.empty:
        df_liq = pd.DataFrame({"walcl": walcl, "tga": tga}).sort_index().ffill().dropna()
        if not rrp.empty:
            rrp_aligned = (
                rrp.reindex(df_liq.index.union(rrp.index))
                .sort_index()
                .ffill()
                .reindex(df_liq.index)
                .fillna(0.0)
            )
        else:
            rrp_aligned = 0.0
        net_liq = (df_liq["walcl"] / 1e6) - (df_liq["tga"] / 1e6) - (rrp_aligned / 1e3)
        net_liq = net_liq.resample("W-WED").last().dropna()

    # M2 YoY (%) 및 M1/M2 비율 (%)
    m2_yoy = (m2.pct_change(12) * 100).dropna() if len(m2) > 12 else empty_s
    m1_m2 = empty_s
    if not m1.empty and not m2.empty:
        df_m = pd.DataFrame({"m1": m1, "m2": m2}).dropna()
        df_m = df_m[df_m.index >= pd.Timestamp("2020-05-01")]  # 2020.05 M1 정의 변경 이후 기준
        if not df_m.empty:
            m1_m2 = (df_m["m1"] / df_m["m2"]) * 100

    return {
        "net_liq": net_liq,
        "m2_yoy": m2_yoy,
        "m1_m2": m1_m2,
        "hy": raw.get("hy", empty_s),
        "nfci": raw.get("nfci", empty_s),
        "kr10y": raw.get("kr10y", empty_s),
        "sp500": sp500_hist,
        "errors": errors,
    }

def load_liquidity_data(api_key):
    empty_s = pd.Series(dtype=float, index=pd.DatetimeIndex([]))
    if not api_key:
        return {
            "net_liq": empty_s,
            "m2_yoy": empty_s,
            "m1_m2": empty_s,
            "hy": empty_s,
            "nfci": empty_s,
            "kr10y": empty_s,
            "sp500": empty_s,
            "errors": {},
        }
    return _load_liquidity_data_cached(api_key)

# 네이버 금융 모바일 API: 시총·PER·PBR·배당률·평균목표가·투자의견 + 개별 리포트 목록(링크 포함) 조회
def fetch_naver_stock_summary(clean_code):
    headers = {"User-Agent": "Mozilla/5.0"}
    out = {
        "market_cap": None,
        "per": None,
        "pbr": None,
        "div_yield": None,
        "target_mean": None,
        "rec_text": None,
        "report_date": None,
        "reports": [],
    }

    try:
        url = f"https://m.stock.naver.com/api/stock/{clean_code}/integration"
        res = requests.get(url, headers=headers, timeout=5)
        if res.status_code == 200:
            data = res.json()
            for item in data.get("totalInfos", []):
                code = item.get("code", "")
                val = str(item.get("value", "")).strip()
                if code == "marketValue" and val:
                    out["market_cap"] = val
                elif code == "per" and val and val != "N/A":
                    out["per"] = val
                elif code == "pbr" and val and val != "N/A":
                    out["pbr"] = val
                elif code == "dividendYieldRatio" and val and val != "N/A":
                    out["div_yield"] = val

            cons = data.get("consensusInfo") or {}
            tp = cons.get("priceTargetMean")
            if tp:
                out["target_mean"] = float(str(tp).replace(",", ""))
            rec = cons.get("recommMean")
            if rec:
                out["rec_text"] = f"{rec} / 5.0"
            if cons.get("createDate"):
                out["report_date"] = str(cons.get("createDate"))[:10]

            researches = data.get("researches") or []
            if isinstance(researches, list):
                for r in researches[:6]:
                    raw_date = str(
                        r.get("wdt") or r.get("writeDate") or r.get("wdate") or ""
                    ).strip()
                    if len(raw_date) == 8 and raw_date.isdigit():
                        rdate = f"{raw_date[2:4]}.{raw_date[4:6]}.{raw_date[6:8]}"
                    else:
                        rdate = raw_date[:10]

                    broker = str(
                        r.get("bnm") or r.get("brokerName") or r.get("officeName") or "-"
                    ).strip()
                    title = str(r.get("tit") or r.get("title") or "-").strip()
                    rid = r.get("id") or r.get("nid")

                    link_url = (
                        f"https://finance.naver.com/research/company_read.naver?nid={rid}"
                        if rid
                        else f"https://finance.naver.com/research/company_list.naver?searchType=itemCode&itemCode={clean_code}"
                    )

                    if broker != "-" or title != "-":
                        out["reports"].append({
                            "date": rdate,
                            "broker": broker,
                            "title": title,
                            "url": link_url,
                        })

                if out["reports"] and out["reports"][0]["date"]:
                    out["report_date"] = out["reports"][0]["date"]
    except Exception:
        pass

    return out

def fetch_naver_etf_full(clean_code):
    headers = {"User-Agent": "Mozilla/5.0"}
    price_str = None
    r1d = r1w = r1m = r6m = r1y = None
    try:
        basic_url = f"https://m.stock.naver.com/api/stock/{clean_code}/basic"
        res = requests.get(basic_url, headers=headers, timeout=5)
        if res.status_code == 200:
            data = res.json()
            p = data.get("closePrice")
            r = data.get("fluctuationsRatio")
            if p:
                price_val = float(str(p).replace(",", ""))
                price_str = f"{price_val:,.0f}원"
            if r is not None:
                r1d = float(str(r).replace(",", ""))
    except Exception:
        pass
    try:
        hist_url = f"https://m.stock.naver.com/api/stock/{clean_code}/price?pageSize=260&page=1"
        res = requests.get(hist_url, headers=headers, timeout=5)
        if res.status_code == 200:
            items = res.json()
            if isinstance(items, list) and len(items) >= 2:
                closes = [float(str(it.get("closePrice", "0")).replace(",", "")) for it in items if it.get("closePrice")]
                if len(closes) >= 2 and closes[0] > 0:
                    last = closes[0]
                    if price_str is None:
                        price_str = f"{last:,.0f}원"
                    def calc_ret_desc(days_back):
                        if len(closes) > days_back and closes[days_back] > 0:
                            return ((last - closes[days_back]) / closes[days_back]) * 100
                        return None
                    if r1d is None:
                        r1d = calc_ret_desc(1)
                    r1w = calc_ret_desc(5)
                    r1m = calc_ret_desc(21)
                    r6m = calc_ret_desc(126)
                    r1y = calc_ret_desc(252)
    except Exception:
        pass
    return price_str, r1d, r1w, r1m, r6m, r1y

# 한국 10년물 국채금리 (병렬 로드된 FRED API 결과 우선 → 실패/미설정 시 국고채 ETF 폴백)
def get_kr_10y_bond(kr10y_series=None, kr10y_err=None):
    if kr10y_series is not None and len(kr10y_series) >= 2:
        last_val = kr10y_series.iloc[-1]
        prev_val = kr10y_series.iloc[-2]
        last_date = kr10y_series.index[-1].strftime("%Y-%m")
        diff = last_val - prev_val
        return "한국 10년물 국채금리 (%)", f"{last_val:,.2f}%", f"{diff:+.2f}%p", f"FRED API ({last_date})"

    for etf_code, etf_name in [
        ("148070.KS", "국고채10년 ETF (148070)"),
        ("152380.KS", "국고채선물10년 ETF (152380)"),
    ]:
        last, _, pct = fetch_price(etf_code)
        if last is not None and pct is not None:
            return etf_name, f"{last:,.0f}원", f"{pct:+.2f}%", "금리 대신 ETF (Yahoo Finance)"

    reason = kr10y_err or "FRED_API_KEY 미설정"
    return "한국 10년물 국채금리 (%)", "데이터 없음", None, f"원인: {reason[:40]}"

def fmt_ret_badge(val):
    if val is None or pd.isna(val):
        return "<span class='ret-na'>-</span>"
    if val > 0:
        return f"<span class='ret-badge ret-up'>{val:+.2f}%</span>"
    elif val < 0:
        return f"<span class='ret-badge ret-down'>{val:+.2f}%</span>"
    return f"<span class='ret-badge ret-flat'>{val:+.2f}%</span>"

def fmt_hold_cell(weight):
    if weight is None or pd.isna(weight) or weight <= 0:
        return ""
    elif weight >= 10:
        return "<span class='hold-dot hold-high' title='10% 이상'></span>"
    elif weight >= 5:
        return "<span class='hold-dot hold-mid' title='5% 이상'></span>"
    else:
        return "<span class='hold-dot hold-low' title='5% 미만'></span>"

# ETF 원시 데이터만 캐싱 (PC/모바일 전환 시 재조회 없이 즉시 테이블 재생성)
@st.cache_data(ttl=240, show_spinner=False)
def fetch_etf_rows_cached(item_list):
    rows = []
    for name, symbol, weight in item_list:
        clean_code = symbol.replace(".KS", "").replace(".KQ", "")
        price_str = "조회 불가"
        r1d = r1w = r1m = r6m = r1y = None
        is_kr = symbol.endswith((".KS", ".KQ"))
        try:
            hist = yf.Ticker(symbol).history(period="14mo")["Close"].dropna()
            if len(hist) >= 2:
                last = float(hist.iloc[-1])
                price_str = f"{last:,.0f}원" if is_kr else f"${last:,.2f}"

                def calc_ret(days_back):
                    if len(hist) > days_back:
                        prev = float(hist.iloc[-(days_back + 1)])
                        return ((last - prev) / prev) * 100
                    return None

                r1d = calc_ret(1)
                r1w = calc_ret(5)
                r1m = calc_ret(21)
                r6m = calc_ret(126)
                r1y = calc_ret(252)
            elif is_kr:
                fb_p, fb_1d, fb_1w, fb_1m, fb_6m, fb_1y = fetch_naver_etf_full(clean_code)
                if fb_p:
                    price_str, r1d, r1w, r1m, r6m, r1y = fb_p, fb_1d, fb_1w, fb_1m, fb_6m, fb_1y
        except Exception:
            if is_kr:
                fb_p, fb_1d, fb_1w, fb_1m, fb_6m, fb_1y = fetch_naver_etf_full(clean_code)
                if fb_p:
                    price_str, r1d, r1w, r1m, r6m, r1y = fb_p, fb_1d, fb_1w, fb_1m, fb_6m, fb_1y

        rows.append({
            "name": name,
            "clean_code": clean_code,
            "price_str": price_str,
            "r1d": r1d,
            "r1w": r1w,
            "r1m": r1m,
            "r6m": r6m,
            "r1y": r1y,
            "weight": weight,
        })
    return rows

def build_etf_html_table(item_list, mobile_view=False):
    rows = fetch_etf_rows_cached(tuple(item_list))
    rows_html = []
    if mobile_view:
        # 모바일: 종목명 · 현재가 · 전일 · 수익률(1M / 6M) · 보유
        for r in rows:
            rows_html.append(
                f"<tr>"
                f"<td class='col-name'>{r['name']}</td>"
                f"<td class='col-price'>{r['price_str']}</td>"
                f"<td>{fmt_ret_badge(r['r1d'])}</td>"
                f"<td>{fmt_ret_badge(r['r1m'])}</td>"
                f"<td>{fmt_ret_badge(r['r6m'])}</td>"
                f"<td>{fmt_hold_cell(r['weight'])}</td>"
                f"</tr>"
            )
        return (
            "<div class='etf-table-wrap'>"
            "<table class='etf-table etf-mob-table'>"
            "<thead>"
            "<tr>"
            "<th rowspan='2'>종목명</th>"
            "<th rowspan='2'>현재가</th>"
            "<th rowspan='2'>전일</th>"
            "<th colspan='2' class='th-group'>수익률</th>"
            "<th rowspan='2'>보유</th>"
            "</tr>"
            "<tr>"
            "<th class='th-sub'>1M</th>"
            "<th class='th-sub'>6M</th>"
            "</tr>"
            "</thead>"
            f"<tbody>{''.join(rows_html)}</tbody>"
            "</table></div>"
        )

    # PC: 전체 9열 테이블 (기존 그대로 유지)
    for r in rows:
        rows_html.append(
            f"<tr>"
            f"<td class='col-name'>{r['name']}</td>"
            f"<td class='col-code'>{r['clean_code']}</td>"
            f"<td class='col-price'>{r['price_str']}</td>"
            f"<td>{fmt_ret_badge(r['r1d'])}</td>"
            f"<td>{fmt_ret_badge(r['r1w'])}</td>"
            f"<td>{fmt_ret_badge(r['r1m'])}</td>"
            f"<td>{fmt_ret_badge(r['r6m'])}</td>"
            f"<td>{fmt_ret_badge(r['r1y'])}</td>"
            f"<td>{fmt_hold_cell(r['weight'])}</td>"
            f"</tr>"
        )
    return (
        "<div class='etf-table-wrap'>"
        "<table class='etf-table'>"
        "<thead>"
        "<tr>"
        "<th rowspan='2'>종목명</th>"
        "<th rowspan='2'>코드</th>"
        "<th rowspan='2'>현재가</th>"
        "<th rowspan='2'>등락(전일)</th>"
        "<th colspan='4' class='th-group'>수익률</th>"
        "<th rowspan='2'>WY 보유</th>"
        "</tr>"
        "<tr>"
        "<th class='th-sub'>1 week</th>"
        "<th class='th-sub'>1 month</th>"
        "<th class='th-sub'>6 month</th>"
        "<th class='th-sub'>1 year</th>"
        "</tr>"
        "</thead>"
        f"<tbody>{''.join(rows_html)}</tbody>"
        "</table></div>"
    )

# 탭 3 종목 데이터 묶음 캐싱 (4분 TTL — 모드/봉/연간·분기 전환 시 즉시 반응)
@st.cache_data(ttl=240, show_spinner=False)
def load_stock_bundle_cached(ticker_sym, clean_code, is_kr_stock):
    tk = yf.Ticker(ticker_sym)
    try:
        info = dict(tk.info or {})
    except Exception:
        info = {}

    naver_sum = fetch_naver_stock_summary(clean_code) if is_kr_stock else {}

    try:
        daily_hist_5y = tk.history(period="5y", interval="1d")
    except Exception:
        daily_hist_5y = pd.DataFrame()

    try:
        apt = dict(tk.analyst_price_targets or {})
    except Exception:
        apt = {}

    def _safe_df(attr_name):
        try:
            df = getattr(tk, attr_name)
            return df if isinstance(df, pd.DataFrame) else pd.DataFrame()
        except Exception:
            return pd.DataFrame()

    try:
        divs = tk.dividends
        if not isinstance(divs, pd.Series):
            divs = pd.Series(dtype=float)
    except Exception:
        divs = pd.Series(dtype=float)

    return {
        "info": info,
        "naver_sum": naver_sum,
        "daily_hist_5y": daily_hist_5y,
        "apt": apt,
        "inc_annual": _safe_df("financials"),
        "bs_annual": _safe_df("balance_sheet"),
        "inc_quarterly": _safe_df("quarterly_financials"),
        "bs_quarterly": _safe_df("quarterly_balance_sheet"),
        "dividends": divs,
    }

@st.cache_data(ttl=240, show_spinner=False)
def fetch_chart_hist_cached(ticker_sym, fetch_per, yf_interval):
    try:
        return yf.Ticker(ticker_sym).history(period=fetch_per, interval=yf_interval)
    except Exception:
        return pd.DataFrame()

def fmt_large_num(val, is_kr=True):
    if val is None or pd.isna(val):
        return "-"
    try:
        v = float(val)
        if is_kr:
            if abs(v) >= 1e12:
                return f"{v / 1e12:,.2f}조"
            elif abs(v) >= 1e8:
                return f"{v / 1e8:,.0f}억"
            return f"{v:,.0f}원"
        else:
            if abs(v) >= 1e12:
                return f"${v / 1e12:,.2f}T"
            elif abs(v) >= 1e9:
                return f"${v / 1e9:,.2f}B"
            elif abs(v) >= 1e6:
                return f"${v / 1e6:,.1f}M"
            return f"${v:,.0f}"
    except Exception:
        return "-"

def get_row_val_from_df(df, row_names, col_idx):
    if df is None or df.empty or col_idx >= len(df.columns):
        return None
    for r in row_names:
        if r in df.index:
            val = df.loc[r].iloc[col_idx]
            if not pd.isna(val):
                return float(val)
    return None

# ==================== 메인 대시보드 (5분마다 자동 갱신) ====================
@st.fragment(run_every="5m")
def show_dashboard(mobile_view=False):
    now_kst = datetime.now(ZoneInfo("Asia/Seoul")).strftime("%Y-%m-%d %H:%M:%S")
    if mobile_view:
        with st.container(key="mob_row_meta"):
            col_time, col_btn = st.columns([1.65, 1.0], vertical_alignment="center")
            with col_time:
                st.caption(f"🕒 {now_kst[5:]} (KST)")
            with col_btn:
                if st.button("🔄 새로고침", use_container_width=True):
                    st.cache_data.clear()
                    st.rerun(scope="fragment")
        tab1, tab2, tab3 = st.tabs(["📊 시장 지표", "⭐ 관심 ETF", "📌 관심종목"])
    else:
        col_time, col_btn = st.columns([4, 1])
        with col_time:
            st.caption(f"🕒 마지막 업데이트: {now_kst} (KST)")
        with col_btn:
            if st.button("🔄 지금 새로고침"):
                st.cache_data.clear()
                st.rerun(scope="fragment")
        tab1, tab2, tab3 = st.tabs(["📊 주요 시장 지표", "⭐ 관심 ETF (퇴직연금)", "📌 관심종목 (개인투자)"])

    # ==================== [시트 1] 주요 시장 지표 ====================
    with tab1:
        fred_api_key = get_fred_api_key()
        liq = load_liquidity_data(fred_api_key)

        kospi_val, kospi_diff, kospi_pct = fetch_price("^KS11")
        kosdaq_val, kosdaq_diff, kosdaq_pct = fetch_price("^KQ11")
        usdkrw_val, usdkrw_diff, usdkrw_pct = fetch_price("KRW=X")
        kr10y_title, kr10y_val_str, kr10y_delta_str, kr10y_src = get_kr_10y_bond(
            liq["kr10y"], liq["errors"].get("kr10y")
        )
        kospi_for, kospi_inst = get_krx_investor("KOSPI")
        kosdaq_for, kosdaq_inst = get_krx_investor("KOSDAQ")

        nasdaq_val, nasdaq_diff, nasdaq_pct = fetch_price("^IXIC")
        sp500_val, sp500_diff, sp500_pct = fetch_price("^GSPC")
        dow_val, dow_diff, dow_pct = fetch_price("^DJI")
        tnx_val, tnx_diff, tnx_pct = fetch_price("^TNX")

        btc_val, btc_diff, btc_pct = fetch_price("BTC-USD")
        eth_val, eth_diff, eth_pct = fetch_price("ETH-USD")
        xrp_val, xrp_diff, xrp_pct = fetch_price("XRP-USD")
        gold_val, gold_diff, gold_pct = fetch_price("GC=F")

        BOX_HEIGHT = 185
        MOB_H_FLOW = 152
        MOB_H_CARD = 144

        # --- 국내시장 ---
        with st.container(border=True, key="group_kr"):
            st.markdown("<div class='pill-badge pill-kr'>🇰🇷 국내시장 (Korea Market & FX)</div>", unsafe_allow_html=True)
            if mobile_view:
                with st.container(key="mob_2col_kr_1"):
                    c1, c2 = st.columns(2)
                    with c1:
                        with st.container(border=True, height=MOB_H_FLOW, key="kr_box1"):
                            st.metric("코스피", f"{kospi_val:,.2f}" if kospi_val is not None else "없음", f"{kospi_pct:+.2f}%" if kospi_pct is not None else None)
                            st.markdown(f"<div style='font-size:11px; line-height:1.35;'><b>외인:</b> {kospi_for}<br><b>기관:</b> {kospi_inst}</div>", unsafe_allow_html=True)
                    with c2:
                        with st.container(border=True, height=MOB_H_FLOW, key="kr_box2"):
                            st.metric("코스닥", f"{kosdaq_val:,.2f}" if kosdaq_val is not None else "없음", f"{kosdaq_pct:+.2f}%" if kosdaq_pct is not None else None)
                            st.markdown(f"<div style='font-size:11px; line-height:1.35;'><b>외인:</b> {kosdaq_for}<br><b>기관:</b> {kosdaq_inst}</div>", unsafe_allow_html=True)
                with st.container(key="mob_2col_kr_2"):
                    c3, c4 = st.columns(2)
                    with c3:
                        with st.container(border=True, height=MOB_H_CARD, key="kr_box3"):
                            st.metric("원/달러 환율", f"{usdkrw_val:,.1f}원" if usdkrw_val is not None else "없음", f"{usdkrw_pct:+.2f}%" if usdkrw_pct is not None else None)
                            st.caption("USD/KRW  \nYahoo Finance")
                    with c4:
                        with st.container(border=True, height=MOB_H_CARD, key="kr_box4"):
                            short_kr10y_title = "한국 10년 국채" if "국채금리" in kr10y_title else kr10y_title
                            st.metric(short_kr10y_title, kr10y_val_str, kr10y_delta_str)
                            st.caption(f"{kr10y_src}")
            else:
                r1_c1, r1_c2, r1_c3, r1_c4 = st.columns(4)
                with r1_c1:
                    with st.container(border=True, height=BOX_HEIGHT, key="kr_box1"):
                        st.metric("코스피 지수", f"{kospi_val:,.2f}" if kospi_val is not None else "데이터 없음", f"{kospi_pct:+.2f}%" if kospi_pct is not None else None)
                        st.markdown(f"<div style='font-size:14px; line-height:1.5;'><b>외국인:</b> {kospi_for}<br><b>기관:</b> {kospi_inst}</div>", unsafe_allow_html=True)
                with r1_c2:
                    with st.container(border=True, height=BOX_HEIGHT, key="kr_box2"):
                        st.metric("코스닥 지수", f"{kosdaq_val:,.2f}" if kosdaq_val is not None else "데이터 없음", f"{kosdaq_pct:+.2f}%" if kosdaq_pct is not None else None)
                        st.markdown(f"<div style='font-size:14px; line-height:1.5;'><b>외국인:</b> {kosdaq_for}<br><b>기관:</b> {kosdaq_inst}</div>", unsafe_allow_html=True)
                with r1_c3:
                    with st.container(border=True, height=BOX_HEIGHT, key="kr_box3"):
                        st.metric("원/달러 환율", f"{usdkrw_val:,.2f}원" if usdkrw_val is not None else "데이터 없음", f"{usdkrw_pct:+.2f}%" if usdkrw_pct is not None else None)
                        st.caption("USD/KRW 기준  \nYahoo Finance")
                with r1_c4:
                    with st.container(border=True, height=BOX_HEIGHT, key="kr_box4"):
                        st.metric(kr10y_title, kr10y_val_str, kr10y_delta_str)
                        st.caption(f"KR 10Y Treasury  \n{kr10y_src}")

        # --- 미국시장 ---
        with st.container(border=True, key="group_us"):
            st.markdown("<div class='pill-badge pill-us'>🇺🇸 미국시장 (US Market & Yield)</div>", unsafe_allow_html=True)
            if mobile_view:
                with st.container(key="mob_2col_us_1"):
                    c1, c2 = st.columns(2)
                    with c1:
                        with st.container(border=True, height=MOB_H_CARD, key="us_box1"):
                            st.metric("나스닥", f"{nasdaq_val:,.2f}" if nasdaq_val is not None else "없음", f"{nasdaq_pct:+.2f}%" if nasdaq_pct is not None else None)
                            st.caption("NASDAQ  \nYahoo Finance")
                    with c2:
                        with st.container(border=True, height=MOB_H_CARD, key="us_box2"):
                            st.metric("S&P 500", f"{sp500_val:,.2f}" if sp500_val is not None else "없음", f"{sp500_pct:+.2f}%" if sp500_pct is not None else None)
                            st.caption("S&P 500  \nYahoo Finance")
                with st.container(key="mob_2col_us_2"):
                    c3, c4 = st.columns(2)
                    with c3:
                        with st.container(border=True, height=MOB_H_CARD, key="us_box3"):
                            st.metric("다우존스", f"{dow_val:,.2f}" if dow_val is not None else "없음", f"{dow_pct:+.2f}%" if dow_pct is not None else None)
                            st.caption("DOW Index  \nYahoo Finance")
                    with c4:
                        with st.container(border=True, height=MOB_H_CARD, key="us_box4"):
                            st.metric("미국 10년 국채", f"{tnx_val:,.2f}%" if tnx_val is not None else "없음", f"{tnx_diff:+.2f}%p" if tnx_diff is not None else None)
                            st.caption("US 10Y Yield  \nYahoo Finance")
            else:
                r2_c1, r2_c2, r2_c3, r2_c4 = st.columns(4)
                with r2_c1:
                    with st.container(border=True, height=BOX_HEIGHT, key="us_box1"):
                        st.metric("나스닥 (NASDAQ)", f"{nasdaq_val:,.2f}" if nasdaq_val is not None else "데이터 없음", f"{nasdaq_pct:+.2f}%" if nasdaq_pct is not None else None)
                        st.caption("NASDAQ Composite  \nYahoo Finance")
                with r2_c2:
                    with st.container(border=True, height=BOX_HEIGHT, key="us_box2"):
                        st.metric("S&P 500", f"{sp500_val:,.2f}" if sp500_val is not None else "데이터 없음", f"{sp500_pct:+.2f}%" if sp500_pct is not None else None)
                        st.caption("S&P 500 Index  \nYahoo Finance")
                with r2_c3:
                    with st.container(border=True, height=BOX_HEIGHT, key="us_box3"):
                        st.metric("다우존스 (DOW)", f"{dow_val:,.2f}" if dow_val is not None else "데이터 없음", f"{dow_pct:+.2f}%" if dow_pct is not None else None)
                        st.caption("Dow Jones Industrial Average  \nYahoo Finance")
                with r2_c4:
                    with st.container(border=True, height=BOX_HEIGHT, key="us_box4"):
                        st.metric("미국 10년물 국채금리 (%)", f"{tnx_val:,.2f}%" if tnx_val is not None else "데이터 없음", f"{tnx_diff:+.2f}%p" if tnx_diff is not None else None)
                        st.caption("US 10Y Treasury Yield  \nYahoo Finance")

        # --- 코인 및 금 ---
        with st.container(border=True, key="group_alt"):
            st.markdown("<div class='pill-badge pill-alt'>🪙 코인 및 금 (Crypto & Gold)</div>", unsafe_allow_html=True)
            if mobile_view:
                with st.container(key="mob_2col_alt_1"):
                    c1, c2 = st.columns(2)
                    with c1:
                        with st.container(border=True, height=MOB_H_CARD, key="alt_box1"):
                            st.metric("비트코인 (BTC)", f"${btc_val:,.0f}" if btc_val is not None else "없음", f"{btc_pct:+.2f}%" if btc_pct is not None else None)
                            st.caption("BTC/USD  \nYahoo Finance")
                    with c2:
                        with st.container(border=True, height=MOB_H_CARD, key="alt_box2"):
                            st.metric("이더리움 (ETH)", f"${eth_val:,.2f}" if eth_val is not None else "없음", f"{eth_pct:+.2f}%" if eth_pct is not None else None)
                            st.caption("ETH/USD  \nYahoo Finance")
                with st.container(key="mob_2col_alt_2"):
                    c3, c4 = st.columns(2)
                    with c3:
                        with st.container(border=True, height=MOB_H_CARD, key="alt_box3"):
                            st.metric("리플 (XRP)", f"${xrp_val:,.4f}" if xrp_val is not None else "없음", f"{xrp_pct:+.2f}%" if xrp_pct is not None else None)
                            st.caption("XRP/USD  \nYahoo Finance")
                    with c4:
                        with st.container(border=True, height=MOB_H_CARD, key="alt_box4"):
                            st.metric("금 선물 (Gold)", f"${gold_val:,.2f}" if gold_val is not None else "없음", f"{gold_pct:+.2f}%" if gold_pct is not None else None)
                            st.caption("COMEX (oz)  \nYahoo Finance")
            else:
                r3_c1, r3_c2, r3_c3, r3_c4 = st.columns(4)
                with r3_c1:
                    with st.container(border=True, height=BOX_HEIGHT, key="alt_box1"):
                        st.metric("비트코인 (BTC)", f"${btc_val:,.0f}" if btc_val is not None else "데이터 없음", f"{btc_pct:+.2f}%" if btc_pct is not None else None)
                        st.caption("BTC/USD  \nYahoo Finance")
                with r3_c2:
                    with st.container(border=True, height=BOX_HEIGHT, key="alt_box2"):
                        st.metric("이더리움 (ETH)", f"${eth_val:,.2f}" if eth_val is not None else "데이터 없음", f"{eth_pct:+.2f}%" if eth_pct is not None else None)
                        st.caption("ETH/USD  \nYahoo Finance")
                with r3_c3:
                    with st.container(border=True, height=BOX_HEIGHT, key="alt_box3"):
                        st.metric("리플 (XRP)", f"${xrp_val:,.4f}" if xrp_val is not None else "데이터 없음", f"{xrp_pct:+.2f}%" if xrp_pct is not None else None)
                        st.caption("XRP/USD  \nYahoo Finance")
                with r3_c4:
                    with st.container(border=True, height=BOX_HEIGHT, key="alt_box4"):
                        st.metric("금 선물 (Gold)", f"${gold_val:,.2f}" if gold_val is not None else "데이터 없음", f"{gold_pct:+.2f}%" if gold_pct is not None else None)
                        st.caption("COMEX Gold Futures (oz)  \nYahoo Finance")

        # ==================== [시트 1 하단] 글로벌 유동성 (FRED 공식 API · 병렬 조회) ====================
        liq_periods = ["1년", "3년", "5년"]
        liq_modes = ["하이일드 스프레드 vs M2 YoY", "M1/M2 비율 vs 금융환경지수(NFCI)"]
        liq_p_idx = liq_periods.index(st.session_state["state_liq_period"])
        liq_m_idx = liq_modes.index(st.session_state["state_liq_chart_mode"])

        with st.container(border=True, key="group_liq"):
            if mobile_view:
                st.markdown("<div class='pill-badge pill-liq'>💧 글로벌 유동성 (FRED API)</div>", unsafe_allow_html=True)
                liq_years = st.radio(
                    "유동성 기간",
                    liq_periods,
                    index=liq_p_idx,
                    horizontal=True,
                    label_visibility="collapsed",
                    key="tab1_liq_period_mob",
                    on_change=_sync_state,
                    args=("tab1_liq_period_mob", "state_liq_period"),
                )
            else:
                lh1, lh2 = st.columns([3.5, 1.0])
                with lh1:
                    st.markdown("<div class='pill-badge pill-liq'>💧 글로벌 유동성 (Global Liquidity · FRED API)</div>", unsafe_allow_html=True)
                with lh2:
                    liq_years = st.radio(
                        "유동성 기간",
                        liq_periods,
                        index=liq_p_idx,
                        horizontal=True,
                        label_visibility="collapsed",
                        key="tab1_liq_period_pc",
                        on_change=_sync_state,
                        args=("tab1_liq_period_pc", "state_liq_period"),
                    )

            if not fred_api_key:
                st.info(
                    "**FRED 공식 API 키가 아직 등록되지 않았습니다.** "
                    "Streamlit Cloud 우측 하단 **`Manage app` → `⋮` → `Settings` → `Secrets`**에 "
                    "`FRED_API_KEY = \"발급받은_32자리_키\"`를 입력하고 저장해 주세요. "
                    "(키 등록 전에는 로딩 지연을 막기 위해 외부 요청을 건너뜁니다.)"
                )
            else:
                liq_errors = {k: v for k, v in liq["errors"].items() if k != "kr10y"}
                if liq_errors:
                    err_summary = ", ".join(f"{k.upper()}({v})" for k, v in liq_errors.items())
                    st.warning(f"일부 FRED 지표 조회 실패: {err_summary}")

                def last_two(s):
                    if s is not None and len(s) >= 2 and isinstance(s.index, pd.DatetimeIndex):
                        return s.iloc[-1], s.iloc[-1] - s.iloc[-2], s.index[-1].strftime("%y.%m.%d")
                    elif s is not None and len(s) == 1 and isinstance(s.index, pd.DatetimeIndex):
                        return s.iloc[-1], None, s.index[-1].strftime("%y.%m.%d")
                    return None, None, "-"

                nl_v, nl_d, nl_dt = last_two(liq["net_liq"])
                m2_v, m2_d, m2_dt = last_two(liq["m2_yoy"])
                mm_v, mm_d, mm_dt = last_two(liq["m1_m2"])
                hy_v, hy_d, hy_dt = last_two(liq["hy"])
                nf_v, nf_d, nf_dt = last_two(liq["nfci"])

                if mobile_view:
                    with st.container(key="mob_2col_liq_1"):
                        c1, c2 = st.columns(2)
                        with c1:
                            with st.container(border=True, height=MOB_H_CARD, key="liq_box1"):
                                st.metric("연준 순유동성", f"${nl_v:,.2f}T" if nl_v is not None else "없음", f"{nl_d:+.2f}T" if nl_d is not None else None)
                                st.caption(f"WALCL-TGA-RRP  \n주간 ({nl_dt})")
                        with c2:
                            with st.container(border=True, height=MOB_H_CARD, key="liq_box2"):
                                st.metric("미국 M2 YoY", f"{m2_v:+.2f}%" if m2_v is not None else "없음", f"{m2_d:+.2f}%p" if m2_d is not None else None)
                                st.caption(f"총통화 전년비  \n월간 ({m2_dt})")
                    with st.container(key="mob_2col_liq_2"):
                        c3, c4 = st.columns(2)
                        with c3:
                            with st.container(border=True, height=MOB_H_CARD, key="liq_box3"):
                                st.metric("M1 / M2 비율", f"{mm_v:.1f}%" if mm_v is not None else "없음", f"{mm_d:+.2f}%p" if mm_d is not None else None)
                                st.caption(f"단기 대기 자금  \n월간 ({mm_dt})")
                        with c4:
                            with st.container(border=True, height=MOB_H_CARD, key="liq_box4"):
                                st.metric("HY 스프레드", f"{hy_v:.2f}%" if hy_v is not None else "없음", f"{hy_d:+.2f}%p" if hy_d is not None else None, delta_color="inverse")
                                st.caption(f"낮을수록 안정  \n일간 ({hy_dt})")
                    with st.container(border=True, height=118, key="liq_box5"):
                        st.metric("금융환경지수 (NFCI)", f"{nf_v:+.2f}" if nf_v is not None else "없음", f"{nf_d:+.2f}" if nf_d is not None else None, delta_color="inverse")
                        st.caption(f"0 미만 시 유동성 완화 · 주간 ({nf_dt})")
                else:
                    LIQ_BOX_H = 185
                    lc1, lc2, lc3, lc4, lc5 = st.columns(5)
                    with lc1:
                        with st.container(border=True, height=LIQ_BOX_H, key="liq_box1"):
                            st.metric("연준 순유동성 ($T)", f"${nl_v:,.2f}T" if nl_v is not None else "데이터 없음", f"{nl_d:+.2f}T" if nl_d is not None else None)
                            st.caption(f"WALCL - TGA - RRP  \n주간 ({nl_dt})")
                    with lc2:
                        with st.container(border=True, height=LIQ_BOX_H, key="liq_box2"):
                            st.metric("미국 M2 YoY (%)", f"{m2_v:+.2f}%" if m2_v is not None else "데이터 없음", f"{m2_d:+.2f}%p" if m2_d is not None else None)
                            st.caption(f"총통화 전년비 증감  \n월간 ({m2_dt})")
                    with lc3:
                        with st.container(border=True, height=LIQ_BOX_H, key="liq_box3"):
                            st.metric("M1 / M2 비율 (%)", f"{mm_v:.1f}%" if mm_v is not None else "데이터 없음", f"{mm_d:+.2f}%p" if mm_d is not None else None)
                            st.caption(f"단기 대기 자금 비중  \n월간 ({mm_dt})")
                    with lc4:
                        with st.container(border=True, height=LIQ_BOX_H, key="liq_box4"):
                            st.metric("하이일드 스프레드", f"{hy_v:.2f}%" if hy_v is not None else "데이터 없음", f"{hy_d:+.2f}%p" if hy_d is not None else None, delta_color="inverse")
                            st.caption(f"신용위험 (낮을수록 안정)  \n일간 ({hy_dt})")
                    with lc5:
                        with st.container(border=True, height=LIQ_BOX_H, key="liq_box5"):
                            st.metric("금융환경지수 (NFCI)", f"{nf_v:+.2f}" if nf_v is not None else "데이터 없음", f"{nf_d:+.2f}" if nf_d is not None else None, delta_color="inverse")
                            st.caption(f"0 미만 시 유동성 완화  \n주간 ({nf_dt})")

                st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)

                # 유동성 차트 기간 필터링
                yr_num = {"1년": 1, "3년": 3, "5년": 5}[liq_years]
                cutoff_dt = pd.Timestamp.now() - pd.DateOffset(years=yr_num)
                plotly_cfg = {"displayModeBar": False} if mobile_view else {}

                def _build_liq_left(chart_h):
                    nl_s = filter_since(liq["net_liq"], cutoff_dt)
                    sp_s = filter_since(liq["sp500"], cutoff_dt)
                    if nl_s.empty or sp_s.empty:
                        return None
                    fig = make_subplots(specs=[[{"secondary_y": True}]])
                    fig.add_trace(
                        go.Scatter(
                            x=nl_s.index, y=nl_s.values,
                            name="순유동성 ($T)" if mobile_view else "연준 순유동성 ($T)",
                            mode="lines",
                            line=dict(color="#3730A3", width=2),
                            fill="tozeroy",
                            fillcolor="rgba(55, 48, 163, 0.08)",
                        ),
                        secondary_y=False,
                    )
                    fig.add_trace(
                        go.Scatter(
                            x=sp_s.index, y=sp_s.values,
                            name="S&P 500",
                            mode="lines",
                            line=dict(color="#DC2626", width=1.8),
                        ),
                        secondary_y=True,
                    )
                    fig.update_layout(
                        height=chart_h,
                        template="plotly_white",
                        hovermode="x unified",
                        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1, font=dict(size=10 if mobile_view else 11)),
                        margin=dict(l=6, r=6, t=30 if mobile_view else 34, b=12 if mobile_view else 16),
                    )
                    fig.update_yaxes(title_text="" if mobile_view else "$T", secondary_y=False, showgrid=True, fixedrange=mobile_view)
                    fig.update_yaxes(title_text="" if mobile_view else "S&P 500", secondary_y=True, showgrid=False, fixedrange=mobile_view)
                    if mobile_view:
                        fig.update_xaxes(fixedrange=True)
                    return fig

                def _build_liq_right(mode_val, chart_h):
                    fig = make_subplots(specs=[[{"secondary_y": True}]])
                    has_data = False
                    if mode_val == "하이일드 스프레드 vs M2 YoY":
                        hy_s = filter_since(liq["hy"], cutoff_dt)
                        m2_s = filter_since(liq["m2_yoy"], cutoff_dt)
                        if not hy_s.empty:
                            has_data = True
                            fig.add_trace(
                                go.Scatter(x=hy_s.index, y=hy_s.values, name="HY (%)" if mobile_view else "하이일드 스프레드 (%)", mode="lines", line=dict(color="#E11D48", width=1.8)),
                                secondary_y=False,
                            )
                        if not m2_s.empty:
                            has_data = True
                            fig.add_trace(
                                go.Scatter(x=m2_s.index, y=m2_s.values, name="M2 YoY (%)" if mobile_view else "미국 M2 YoY (%)", mode="lines", line=dict(color="#0F766E", width=2)),
                                secondary_y=True,
                            )
                        fig.update_yaxes(title_text="" if mobile_view else "HY Spread (%)", secondary_y=False, fixedrange=mobile_view)
                        fig.update_yaxes(title_text="" if mobile_view else "M2 YoY (%)", secondary_y=True, showgrid=False, fixedrange=mobile_view)
                    else:
                        mm_s = filter_since(liq["m1_m2"], cutoff_dt)
                        nf_s = filter_since(liq["nfci"], cutoff_dt)
                        if not mm_s.empty:
                            has_data = True
                            fig.add_trace(
                                go.Scatter(x=mm_s.index, y=mm_s.values, name="M1/M2 (%)" if mobile_view else "M1 / M2 비율 (%)", mode="lines", line=dict(color="#2563EB", width=2)),
                                secondary_y=False,
                            )
                        if not nf_s.empty:
                            has_data = True
                            fig.add_trace(
                                go.Scatter(x=nf_s.index, y=nf_s.values, name="NFCI" if mobile_view else "금융환경지수 (NFCI)", mode="lines", line=dict(color="#D97706", width=1.8)),
                                secondary_y=True,
                            )
                            fig.add_hline(y=0, line_dash="dot", line_color="#94A3B8", secondary_y=True)
                        fig.update_yaxes(title_text="" if mobile_view else "M1/M2 (%)", secondary_y=False, fixedrange=mobile_view)
                        fig.update_yaxes(title_text="" if mobile_view else "NFCI", secondary_y=True, showgrid=False, fixedrange=mobile_view)
                    if not has_data:
                        return None
                    if mobile_view:
                        fig.update_xaxes(fixedrange=True)
                    fig.update_layout(
                        height=chart_h,
                        template="plotly_white",
                        hovermode="x unified",
                        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1, font=dict(size=10 if mobile_view else 11)),
                        margin=dict(l=6, r=6, t=30 if mobile_view else 34, b=12 if mobile_view else 16),
                    )
                    return fig

                if mobile_view:
                    st.markdown(
                        f"<div style='font-size:12.5px; font-weight:700; color:#1B365D; margin:2px 0 4px 0;'>"
                        f"연준 순유동성 ($T) vs S&amp;P 500 ({liq_years})</div>",
                        unsafe_allow_html=True,
                    )
                    fig_l = _build_liq_left(260)
                    if fig_l is not None:
                        st.plotly_chart(fig_l, use_container_width=True, config=plotly_cfg)
                    else:
                        st.info("연준 순유동성 차트 데이터를 불러오지 못했습니다.")

                    st.markdown("<div style='height:6px;'></div>", unsafe_allow_html=True)
                    liq_chart_mode = st.radio(
                        "우측 차트 선택",
                        liq_modes,
                        index=liq_m_idx,
                        horizontal=True,
                        label_visibility="collapsed",
                        key="tab1_liq_chart_mode_mob",
                        on_change=_sync_state,
                        args=("tab1_liq_chart_mode_mob", "state_liq_chart_mode"),
                    )
                    fig_r = _build_liq_right(liq_chart_mode, 260)
                    if fig_r is not None:
                        st.plotly_chart(fig_r, use_container_width=True, config=plotly_cfg)
                    else:
                        st.info("유동성 차트 데이터를 불러오지 못했습니다.")
                else:
                    # PC: 차트 헤더 행을 한 줄로 분리해 두 그래프의 상·하단 높이를 동일하게 정렬
                    hdr_l, hdr_r = st.columns(2, vertical_alignment="center")
                    with hdr_l:
                        st.markdown(
                            f"<div style='font-size:13.5px; font-weight:700; color:#1B365D; "
                            f"line-height:1.4; padding:2px 0; margin:0;'>"
                            f"연준 순유동성 ($T) vs S&amp;P 500 ({liq_years})</div>",
                            unsafe_allow_html=True,
                        )
                    with hdr_r:
                        liq_chart_mode = st.radio(
                            "우측 차트 선택",
                            liq_modes,
                            index=liq_m_idx,
                            horizontal=True,
                            label_visibility="collapsed",
                            key="tab1_liq_chart_mode_pc",
                            on_change=_sync_state,
                            args=("tab1_liq_chart_mode_pc", "state_liq_chart_mode"),
                        )

                    ch_l, ch_r = st.columns(2)
                    with ch_l:
                        fig_l = _build_liq_left(300)
                        if fig_l is not None:
                            st.plotly_chart(fig_l, use_container_width=True)
                        else:
                            st.info("연준 순유동성 차트 데이터를 불러오지 못했습니다.")
                    with ch_r:
                        fig_r = _build_liq_right(liq_chart_mode, 300)
                        if fig_r is not None:
                            st.plotly_chart(fig_r, use_container_width=True)
                        else:
                            st.info("유동성 차트 데이터를 불러오지 못했습니다.")

    # ==================== [시트 2] 관심 ETF (퇴직연금) ====================
    with tab2:
        if mobile_view:
            st.markdown("<div style='font-size:15px; font-weight:700; color:#0F172A; margin-bottom:6px;'>⭐ 관심 ETF (퇴직연금)</div>", unsafe_allow_html=True)
            with st.expander(f"📝 WY 포트폴리오 코멘트 ({WY_COMMENT_DATE})", expanded=False):
                st.markdown(f"<div class='wy-comment-box'>{WY_COMMENT}</div>", unsafe_allow_html=True)
            st.caption("1M(21일)·6M(126일) 근사 &nbsp;|&nbsp; 🟩10%↑ 🟨5%↑ 🟧5%미만")
        else:
            st.subheader("⭐ 관심 ETF list (퇴직연금 포트폴리오)")
            st.markdown(
                f"<div class='wy-comment-box'>"
                f"<div class='wy-comment-title'>📝 WY 포트폴리오 코멘트"
                f"<span class='wy-comment-date'>{WY_COMMENT_DATE}</span></div>"
                f"{WY_COMMENT}"
                f"</div>",
                unsafe_allow_html=True,
            )
            st.caption(
                "거래일 기준 근사치: 1 week(5일) · 1 month(21일) · 6 month(126일) · 1 year(252일) &nbsp;|&nbsp; "
                "**WY 보유 기준:** "
                "🟩 10% 이상 &nbsp;&nbsp;"
                "🟨 5% 이상 &nbsp;&nbsp;"
                "🟧 5% 미만 &nbsp;&nbsp;"
                "⬜ 미보유(공란)"
            )
        table_html = build_etf_html_table(WATCHLIST_ETFS, mobile_view=mobile_view)
        st.markdown(table_html, unsafe_allow_html=True)

    # ==================== [시트 3] 관심종목 (개인투자) ====================
    with tab3:
        stock_names = list(WATCHLIST_STOCKS.keys())
        interval_opts = ["일봉", "주봉", "월봉"]
        period_opts = ["6mo", "1y", "2y", "5y", "10y"]

        s_idx = stock_names.index(st.session_state["state_stock_name"])
        i_idx = interval_opts.index(st.session_state["state_chart_interval"])
        p_idx = period_opts.index(st.session_state["state_chart_period"])

        if mobile_view:
            selected_name = st.selectbox(
                "종목 선택",
                stock_names,
                index=s_idx,
                label_visibility="collapsed",
                key="tab3_stock_select_mob",
                on_change=_sync_state,
                args=("tab3_stock_select_mob", "state_stock_name"),
            )
            with st.container(key="mob_2col_t3_ctrl"):
                ctrl_m, ctrl_r = st.columns(2)
                with ctrl_m:
                    chart_interval_label = st.selectbox(
                        "봉 단위",
                        interval_opts,
                        index=i_idx,
                        label_visibility="collapsed",
                        key="tab3_chart_interval_mob",
                        on_change=_sync_state,
                        args=("tab3_chart_interval_mob", "state_chart_interval"),
                    )
                with ctrl_r:
                    chart_period = st.selectbox(
                        "기간",
                        period_opts,
                        index=p_idx,
                        label_visibility="collapsed",
                        key="tab3_chart_period_mob",
                        on_change=_sync_state,
                        args=("tab3_chart_period_mob", "state_chart_period"),
                    )
        else:
            ctrl_l, ctrl_m, ctrl_r = st.columns([3.4, 0.75, 0.75])
            with ctrl_l:
                selected_name = st.radio(
                    "종목 선택",
                    stock_names,
                    index=s_idx,
                    horizontal=True,
                    label_visibility="collapsed",
                    key="tab3_stock_radio_pc",
                    on_change=_sync_state,
                    args=("tab3_stock_radio_pc", "state_stock_name"),
                )
            with ctrl_m:
                chart_interval_label = st.selectbox(
                    "봉 단위",
                    interval_opts,
                    index=i_idx,
                    label_visibility="collapsed",
                    key="tab3_chart_interval_pc",
                    on_change=_sync_state,
                    args=("tab3_chart_interval_pc", "state_chart_interval"),
                )
            with ctrl_r:
                chart_period = st.selectbox(
                    "기간",
                    period_opts,
                    index=p_idx,
                    label_visibility="collapsed",
                    key="tab3_chart_period_pc",
                    on_change=_sync_state,
                    args=("tab3_chart_period_pc", "state_chart_period"),
                )

        ticker_sym = WATCHLIST_STOCKS[selected_name]
        clean_code = ticker_sym.replace(".KS", "").replace(".KQ", "")
        is_kr_stock = ticker_sym.endswith((".KS", ".KQ"))

        bundle = load_stock_bundle_cached(ticker_sym, clean_code, is_kr_stock)
        info = bundle["info"]
        naver_sum = bundle["naver_sum"]
        daily_hist_5y = bundle["daily_hist_5y"]
        daily_hist = daily_hist_5y.tail(252) if not daily_hist_5y.empty else daily_hist_5y

        # 차트용 데이터
        interval_map = {"일봉": ("1d", "일"), "주봉": ("1wk", "주"), "월봉": ("1mo", "월")}
        yf_interval, ma_unit = interval_map[chart_interval_label]

        if chart_interval_label == "일봉":
            if chart_period in ("6mo", "1y", "2y", "5y") and not daily_hist_5y.empty:
                chart_hist = daily_hist_5y.copy()
            else:
                chart_hist = fetch_chart_hist_cached(ticker_sym, chart_period, "1d").copy()
            slice_bars = {"6mo": 126, "1y": 252, "2y": 504, "5y": 1260, "10y": 2520}[chart_period]
        elif chart_interval_label == "주봉":
            fetch_per = "5y" if chart_period in ("6mo", "1y", "2y") else "max"
            chart_hist = fetch_chart_hist_cached(ticker_sym, fetch_per, "1wk").copy()
            slice_bars = {"6mo": 26, "1y": 52, "2y": 104, "5y": 260, "10y": 520}[chart_period]
        else:  # 월봉
            chart_hist = fetch_chart_hist_cached(ticker_sym, "max", "1mo").copy()
            slice_bars = {"6mo": 12, "1y": 24, "2y": 36, "5y": 60, "10y": 120}[chart_period]

        if daily_hist.empty or len(daily_hist) < 2 or chart_hist.empty:
            st.warning(f"{selected_name} ({ticker_sym}) 데이터를 불러오지 못했습니다.")
        else:
            last_close = float(daily_hist["Close"].iloc[-1])
            prev_close = float(daily_hist["Close"].iloc[-2])
            day_pct = ((last_close - prev_close) / prev_close) * 100
            day_vol = float(daily_hist["Volume"].iloc[-1])

            # 52주 최고 / 최저
            w52_high = info.get("fiftyTwoWeekHigh") or daily_hist["High"].max()
            w52_low = info.get("fiftyTwoWeekLow") or daily_hist["Low"].min()
            w52_high_str = f"{w52_high:,.0f}원" if is_kr_stock else f"${w52_high:,.2f}"
            w52_low_str = f"{w52_low:,.0f}원" if is_kr_stock else f"${w52_low:,.2f}"

            yf_mcap = info.get("marketCap")
            mcap_str = fmt_large_num(yf_mcap, is_kr_stock) if yf_mcap else (naver_sum.get("market_cap") or "-")

            yf_per = info.get("trailingPE") or info.get("forwardPE")
            per_str = f"{yf_per:,.2f}배" if yf_per else (naver_sum.get("per") or "-")

            yf_pbr = info.get("priceToBook")
            pbr_str = f"{yf_pbr:,.2f}배" if yf_pbr else (naver_sum.get("pbr") or "-")

            yf_div = info.get("dividendYield")
            if yf_div is not None:
                div_val = yf_div * 100 if yf_div < 1 else yf_div
                div_str = f"{div_val:.2f}%"
            else:
                div_str = naver_sum.get("div_yield") or "-"

            price_fmt = f"{last_close:,.0f}원" if is_kr_stock else f"${last_close:,.2f}"

            # 2) 핵심 지표 6개 카드
            if mobile_view:
                MOB_STK_H = 104
                with st.container(key="mob_2col_t3_m1"):
                    m1, m2 = st.columns(2)
                    with m1:
                        with st.container(border=True, height=MOB_STK_H, key="stk_metric1"):
                            st.metric("현재가", price_fmt, f"{day_pct:+.2f}%")
                    with m2:
                        with st.container(border=True, height=MOB_STK_H, key="stk_metric2"):
                            st.metric("시가총액", mcap_str)
                with st.container(key="mob_2col_t3_m2"):
                    m3, m4 = st.columns(2)
                    with m3:
                        with st.container(border=True, height=MOB_STK_H, key="stk_metric3"):
                            st.metric("PER", per_str)
                    with m4:
                        with st.container(border=True, height=MOB_STK_H, key="stk_metric4"):
                            st.metric("PBR", pbr_str)
                with st.container(key="mob_2col_t3_m3"):
                    m5, m6 = st.columns(2)
                    with m5:
                        with st.container(border=True, height=MOB_STK_H, key="stk_metric5"):
                            st.metric("배당수익률", div_str)
                    with m6:
                        with st.container(border=True, height=MOB_STK_H, key="stk_metric6"):
                            st.metric("거래량", f"{day_vol:,.0f}주", f"고 {w52_high_str}", delta_color="off")
            else:
                m1, m2, m3, m4, m5, m6 = st.columns(6)
                with m1:
                    with st.container(border=True, height=92, key="stk_metric1"):
                        st.metric("현재가", price_fmt, f"{day_pct:+.2f}%")
                with m2:
                    with st.container(border=True, height=92, key="stk_metric2"):
                        st.metric("시가총액", mcap_str)
                with m3:
                    with st.container(border=True, height=92, key="stk_metric3"):
                        st.metric("PER", per_str)
                with m4:
                    with st.container(border=True, height=92, key="stk_metric4"):
                        st.metric("PBR", pbr_str)
                with m5:
                    with st.container(border=True, height=92, key="stk_metric5"):
                        st.metric("배당수익률", div_str)
                with m6:
                    with st.container(border=True, height=92, key="stk_metric6"):
                        st.metric("거래량 (52주 고/저)", f"{day_vol:,.0f}주", f"고 {w52_high_str} / 저 {w52_low_str}", delta_color="off")

            # 3) 인터랙티브 캔들 차트 (일/주/월봉 + 5·10·20·40·60·120 이평선 고정) + 거래량
            ma_config = [
                (5, "#EF4444", f"5{ma_unit}"),
                (10, "#F97316", f"10{ma_unit}"),
                (20, "#EAB308", f"20{ma_unit}"),
                (40, "#22C55E", f"40{ma_unit}"),
                (60, "#3B82F6", f"60{ma_unit}"),
                (120, "#8B5CF6", f"120{ma_unit}"),
            ]
            for window, _, col_name in ma_config:
                chart_hist[col_name] = chart_hist["Close"].rolling(window=window).mean()

            plot_df = chart_hist.tail(slice_bars)

            fig = make_subplots(
                rows=2,
                cols=1,
                shared_xaxes=True,
                vertical_spacing=0.04,
                row_heights=[0.75, 0.25],
            )
            fig.add_trace(
                go.Candlestick(
                    x=plot_df.index,
                    open=plot_df["Open"],
                    high=plot_df["High"],
                    low=plot_df["Low"],
                    close=plot_df["Close"],
                    name="주가",
                    increasing_line_color="#DC2626",
                    decreasing_line_color="#2563EB",
                    increasing_fillcolor="#DC2626",
                    decreasing_fillcolor="#2563EB",
                ),
                row=1, col=1,
            )
            for _, color, col_name in ma_config:
                fig.add_trace(
                    go.Scatter(
                        x=plot_df.index,
                        y=plot_df[col_name],
                        mode="lines",
                        name=col_name,
                        line=dict(color=color, width=1.2 if mobile_view else 1.4),
                    ),
                    row=1, col=1,
                )
            vol_colors = ["#DC2626" if c >= o else "#2563EB" for c, o in zip(plot_df["Close"], plot_df["Open"])]
            fig.add_trace(
                go.Bar(x=plot_df.index, y=plot_df["Volume"], name="거래량", marker_color=vol_colors, opacity=0.65),
                row=2, col=1,
            )
            chart_title = (
                f"{selected_name} {chart_interval_label} ({chart_period})"
                if mobile_view
                else f"{selected_name} ({clean_code}) {chart_interval_label} · 이평선(5·10·20·40·60·120{ma_unit})"
            )
            fig.update_layout(
                title=dict(text=chart_title, font=dict(size=12.5 if mobile_view else 14, color="#1B365D")),
                height=320 if mobile_view else 420,
                template="plotly_white",
                xaxis_rangeslider_visible=False,
                hovermode="x unified",
                legend=dict(
                    orientation="h",
                    yanchor="bottom",
                    y=1.01,
                    xanchor="left" if mobile_view else "right",
                    x=0 if mobile_view else 1,
                    font=dict(size=9.5 if mobile_view else 11),
                ),
                margin=dict(l=6, r=6, t=54 if mobile_view else 42, b=10) if mobile_view else dict(l=15, r=15, t=42, b=15),
            )
            if mobile_view:
                fig.update_xaxes(fixedrange=True)
                fig.update_yaxes(fixedrange=True)
            st.plotly_chart(
                fig,
                use_container_width=True,
                config={"displayModeBar": False} if mobile_view else {},
            )

            # 4) 하단 컨센서스 & 주요 재무제표 렌더링 함수
            def _render_consensus_box():
                st.markdown(
                    "<div class='sub-card-title'>🎯 애널리스트 목표가격 & 리포트 "
                    "<span class='sub-card-note'>(최근 3개월 기준)</span></div>",
                    unsafe_allow_html=True,
                )
                reports = naver_sum.get("reports") or []
                apt = bundle["apt"]

                target_mean = info.get("targetMeanPrice") or apt.get("mean") or naver_sum.get("target_mean")
                target_high = info.get("targetHighPrice") or apt.get("high")
                target_low = info.get("targetLowPrice") or apt.get("low")
                analyst_cnt = info.get("numberOfAnalystOpinions")
                rec_key = info.get("recommendationKey")
                rec_str = str(rec_key).upper().replace("_", " ") if rec_key else (naver_sum.get("rec_text") or "-")
                report_date = naver_sum.get("report_date") or "-"

                if target_mean:
                    upside = ((target_mean - last_close) / last_close) * 100
                    t_mean_str = f"{target_mean:,.0f}원" if is_kr_stock else f"${target_mean:,.2f}"

                    def _fill_cons_cols():
                        c_t1, c_t2, c_t3 = st.columns(3)
                        c_t1.metric("평균 목표가", t_mean_str, f"{upside:+.1f}%")
                        if target_high and target_low:
                            t_high_str = f"{target_high:,.0f}원" if is_kr_stock else f"${target_high:,.2f}"
                            t_low_str = f"{target_low:,.0f}원" if is_kr_stock else f"${target_low:,.2f}"
                            c_t2.metric("최고 목표가" if not mobile_view else "최고", t_high_str)
                            c_t3.metric("최저 목표가" if not mobile_view else "최저", t_low_str)
                        else:
                            c_t2.metric("투자의견", rec_str)
                            c_t3.metric("최근 리포트" if not mobile_view else "최근일", report_date)

                    if mobile_view:
                        with st.container(key="mob_3col_cons"):
                            _fill_cons_cols()
                    else:
                        _fill_cons_cols()

                    if target_high and target_low and target_high > target_low:
                        span = target_high - target_low
                        cur_pos = max(0, min(100, ((last_close - target_low) / span) * 100))
                        mean_pos = max(0, min(100, ((target_mean - target_low) / span) * 100))
                        st.markdown(
                            f"<div class='target-bar-bg'>"
                            f"<div class='target-marker' style='left:{cur_pos}%; background:#0F172A;' title='현재가'></div>"
                            f"<div class='target-marker' style='left:{mean_pos}%; background:#DC2626;' title='평균 목표가'></div>"
                            f"</div>",
                            unsafe_allow_html=True,
                        )
                    if analyst_cnt:
                        st.caption(f"컨센서스: **{rec_str}** ({analyst_cnt}건) · 최근: {report_date}")
                else:
                    st.info("최근 3개월 기준 목표가 컨센서스 데이터가 없습니다.")

                if reports:
                    rep_rows = ""
                    title_lim = 15 if mobile_view else 20
                    for rp in reports[:6]:
                        full_title = rp.get("title", "-")
                        title_short = full_title[:title_lim] + "…" if len(full_title) > title_lim else full_title
                        url = rp.get("url", "#")
                        rep_rows += (
                            f"<tr>"
                            f"<td class='rep-date'>{rp['date']}</td>"
                            f"<td class='rep-broker'>{rp['broker']}</td>"
                            f"<td style='text-align:left; padding-left:6px;'>"
                            f"<a class='rep-link' href='{url}' target='_blank' rel='noopener noreferrer' title='{full_title}'>{title_short}</a>"
                            f"</td>"
                            f"</tr>"
                        )
                    rep_cls = "etf-table rep-table rep-mob-table" if mobile_view else "etf-table rep-table"
                    st.markdown(
                        "<div class='etf-table-wrap' style='margin-top:8px;'>"
                        f"<table class='{rep_cls}'>"
                        "<thead><tr><th>날짜</th><th>증권사</th><th style='text-align:left; padding-left:6px;'>리포트 원문 (클릭)</th></tr></thead>"
                        f"<tbody>{rep_rows}</tbody>"
                        "</table></div>",
                        unsafe_allow_html=True,
                    )

            def _render_financials_box():
                fin_opts = ["연간", "분기"]
                f_idx = fin_opts.index(st.session_state["state_fin_mode"])

                def _draw_fin_header():
                    fin_h1, fin_h2 = st.columns([1.45, 1.0] if mobile_view else [2, 1], vertical_alignment="center")
                    with fin_h1:
                        st.markdown("<div class='sub-card-title' style='margin-bottom:0;'>📑 주요 재무제표</div>", unsafe_allow_html=True)
                    with fin_h2:
                        w_key = "tab3_fin_mode_mob" if mobile_view else "tab3_fin_mode_pc"
                        return st.radio(
                            "재무 기간",
                            fin_opts,
                            index=f_idx,
                            horizontal=True,
                            label_visibility="collapsed",
                            key=w_key,
                            on_change=_sync_state,
                            args=(w_key, "state_fin_mode"),
                        )

                if mobile_view:
                    with st.container(key="mob_row_fin_hdr"):
                        fin_mode = _draw_fin_header()
                else:
                    fin_mode = _draw_fin_header()

                try:
                    if fin_mode == "연간":
                        inc_df = bundle["inc_annual"]
                        bs_df = bundle["bs_annual"]
                    else:
                        inc_df = bundle["inc_quarterly"]
                        bs_df = bundle["bs_quarterly"]
                    divs = bundle["dividends"]

                    if inc_df is not None and not inc_df.empty:
                        max_cols = min(4, len(inc_df.columns))
                        col_indices = list(reversed(range(max_cols)))
                        if fin_mode == "연간":
                            headers = [
                                f"{str(inc_df.columns[i].year)[2:]}년" if mobile_view else f"{inc_df.columns[i].year}년"
                                for i in col_indices
                            ]
                        else:
                            headers = [f"{inc_df.columns[i].strftime('%y.%m')}" for i in col_indices]

                        rev_cells = op_cells = opm_cells = ni_cells = npm_cells = debt_cells = res_cells = div_cells = ""
                        for i in col_indices:
                            col_dt = inc_df.columns[i]
                            rev = get_row_val_from_df(inc_df, ["Total Revenue", "Operating Revenue"], i)
                            op = get_row_val_from_df(inc_df, ["Operating Income", "EBIT"], i)
                            ni = get_row_val_from_df(inc_df, ["Net Income", "Net Income Common Stockholders"], i)

                            tot_liab = get_row_val_from_df(bs_df, ["Total Liabilities Net Minority Interest", "Total Liab"], i)
                            tot_eq = get_row_val_from_df(bs_df, ["Stockholders Equity", "Total Equity Gross Minority Interest", "Total Stockholder Equity"], i)
                            cap_stk = get_row_val_from_df(bs_df, ["Capital Stock", "Common Stock"], i)
                            ret_earn = get_row_val_from_df(bs_df, ["Retained Earnings"], i)
                            apic = get_row_val_from_df(bs_df, ["Additional Paid In Capital"], i)

                            rev_cells += f"<td>{fmt_large_num(rev, is_kr_stock)}</td>"
                            op_cells += f"<td>{fmt_large_num(op, is_kr_stock)}</td>"
                            ni_cells += f"<td>{fmt_large_num(ni, is_kr_stock)}</td>"

                            opm_cells += f"<td>{(op / rev) * 100:.1f}%</td>" if (rev and op and rev != 0) else "<td>-</td>"
                            npm_cells += f"<td>{(ni / rev) * 100:.1f}%</td>" if (rev and ni and rev != 0) else "<td>-</td>"

                            if tot_liab is not None and tot_eq and tot_eq != 0:
                                debt_cells += f"<td>{(tot_liab / tot_eq) * 100:,.1f}%</td>"
                            else:
                                debt_cells += "<td>-</td>"

                            if cap_stk and cap_stk > 0 and (ret_earn is not None or apic is not None):
                                reserve = (ret_earn or 0) + (apic or 0)
                                res_cells += f"<td>{(reserve / cap_stk) * 100:,.0f}%</td>"
                            else:
                                res_cells += "<td>-</td>"

                            calc_div_str = "-"
                            if (
                                divs is not None
                                and not divs.empty
                                and isinstance(divs.index, pd.DatetimeIndex)
                                and not daily_hist_5y.empty
                                and isinstance(daily_hist_5y.index, pd.DatetimeIndex)
                            ):
                                if fin_mode == "연간":
                                    yr = col_dt.year
                                    p_div = divs[divs.index.year == yr].sum()
                                    p_prices = daily_hist_5y[daily_hist_5y.index.year == yr]["Close"]
                                else:
                                    yr = col_dt.year
                                    q_num = (col_dt.month - 1) // 3 + 1
                                    p_div = divs[(divs.index.year == yr) & (((divs.index.month - 1) // 3 + 1) == q_num)].sum()
                                    p_prices = daily_hist_5y[(daily_hist_5y.index.year == yr) & (((daily_hist_5y.index.month - 1) // 3 + 1) == q_num)]["Close"]
                                if p_div > 0 and not p_prices.empty and p_prices.iloc[-1] > 0:
                                    calc_div_str = f"{(p_div / p_prices.iloc[-1]) * 100:.2f}%"
                            div_cells += f"<td>{calc_div_str}</td>"

                        header_html = "".join([f"<th>{h}</th>" for h in headers])
                        div_label = "배당수익률" if mobile_view else ("배당수익률 (연간)" if fin_mode == "연간" else "배당수익률 (분기)")
                        fin_cls = "etf-table fin-mob-table" if mobile_view else "etf-table"

                        fin_html = (
                            "<div class='etf-table-wrap'>"
                            f"<table class='{fin_cls}'>"
                            f"<thead><tr><th>항목</th>{header_html}</tr></thead>"
                            "<tbody>"
                            f"<tr><td class='col-name'>매출액</td>{rev_cells}</tr>"
                            f"<tr><td class='col-name'>영업이익</td>{op_cells}</tr>"
                            f"<tr><td class='col-name'>영업이익률</td>{opm_cells}</tr>"
                            f"<tr><td class='col-name'>당기순이익</td>{ni_cells}</tr>"
                            f"<tr><td class='col-name'>순이익률</td>{npm_cells}</tr>"
                            f"<tr><td class='col-name'>부채비율</td>{debt_cells}</tr>"
                            f"<tr><td class='col-name'>유보율</td>{res_cells}</tr>"
                            f"<tr><td class='col-name'>{div_label}</td>{div_cells}</tr>"
                            "</tbody></table></div>"
                        )
                        st.markdown(fin_html, unsafe_allow_html=True)
                    else:
                        st.info(f"{fin_mode} 재무제표 데이터를 불러오지 못했습니다.")
                except Exception:
                    st.info("재무제표 데이터를 불러오는 중 오류가 발생했습니다.")

            if mobile_view:
                with st.container(border=True, key="sub_card_box_cons"):
                    _render_consensus_box()
                with st.container(border=True, key="sub_card_box_fin"):
                    _render_financials_box()
            else:
                BOT_BOX_HEIGHT = 445
                bot_left, bot_right = st.columns([1.08, 1.42])
                with bot_left:
                    with st.container(border=True, height=BOT_BOX_HEIGHT, key="sub_card_box_cons"):
                        _render_consensus_box()
                with bot_right:
                    with st.container(border=True, height=BOT_BOX_HEIGHT, key="sub_card_box_fin"):
                        _render_financials_box()

show_dashboard(mobile_view=is_mobile)


































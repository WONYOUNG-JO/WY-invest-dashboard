import html
import io
import json
import math
import os
import re
import zipfile
import xml.etree.ElementTree as ET
import streamlit as st
import yfinance as yf
import pandas as pd
import requests
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

st.set_page_config(page_title="Investment Dashboard (created by WY)", layout="wide")

# ==================== [탭 2] 관심 ETF list (퇴직연금 포트폴리오) ====================
WATCHLIST_ETFS = [
    ("TIGER 미국달러단기채권액티브", "329750.KS", 35),
    ("ACE 미국30년국채액티브", "453850.KS", 25),
    ("PLUS 자사주매입고배당주", "0098N0.KS", 2),
    ("TIGER 지주회사", "307520.KS", 1),
    ("TIGER 기술이전바이오액티브", "0015B0.KS", 2),
    ("KODEX 삼성그룹", "102780.KS", 2),
    ("PLUS AI반도체소부장액티브", "445290.KS", 0),
    ("TIGER 반도체TOP10", "396500.KS", 0),
    ("KODEX AI전력핵심설비", "487240.KS", 0),
    ("TIGER 코리아휴머노이드로봇산업", "0148J0.KS", 1),
    ("TIGER 미국테크TOP10 INDXX", "381170.KS", 1),
    ("KODEX 미국우주항공", "446720.KS", 1),
    ("TIGER 미국S&P500배당귀족", "429000.KS", 2),
    ("ACE KRX금현물", "411060.KS", 1),
    ("PLUS 고배당주채권혼합", "251600.KS", 6),
    ("PLUS 태양광&ESS", "457990.KS", 0),
]

# ==================== [탭 3] 관심종목 (개인투자) ====================
WATCHLIST_STOCKS = {
    "삼성전자": "005930.KS",
    "삼성전기": "009150.KS",
    "HD현대일렉트릭": "267260.KS",
    "싸이맥스": "160980.KQ",
    "하나머티리얼즈": "166090.KQ",
    "셀트리온": "068270.KS",
    "삼성에스디에스": "018260.KS",
    "삼성E&A": "028050.KS",
    "GS건설": "006360.KS",
    "경방": "000050.KS",
    "SK텔레콤": "017670.KS",
    "LS": "006260.KS",
    "현대위아": "011210.KS",
}

# OpenDART 공시 피드에 수동으로 더 넣고 싶은 기업이 있으면 ("종목명", "6자리코드") 형태로 추가
EXTRA_DART_STOCKS = []

# ==================== [탭 4] 하워드 막스 사이클 & 개인 전략 메모 (여기만 수정하면 바로 반영) ====================
CURRENT_CYCLE_POINT = "e"          # a ~ h 중 현재 시장 위치 (WY 판단)
CYCLE_UPDATED_DATE = "2026-12-28"  # 메모/사이클 업데이트 날짜
CYCLE_IMAGE_PATH = "assets/market_cycle.jpg"

WY_MEMO_CARDS = [
    {
        "icon": "🧭",
        "title": "현재 판단 & 포지션",
        "accent": "#1B365D",
        "body": (
            "단기·장기채권 및 현금 중심 방어, 상법개정 수혜 ETF"
            "(자사주매입고배당주·지주회사) 2~3%, 기술·반도체·로봇 ETF는 최소 비중 유지"
        ),
    },
    {
        "icon": "⚡",
        "title": "전환 트리거 / 다음 액션",
        "accent": "#0F766E",
        "body": (
            "2027년 초 조정 → 채권 금리 안정 및 순유동성 확장 추세 확인 시 "
            "기술·반도체·로봇 ETF 비중 확대 검토"
        ),
    },
    {
        "icon": "🔄",
        "title": "리스크 & 섹터 순환매 메모",
        "accent": "#B45309",
        "body": (
            "M2 YoY 착시 주의(순유동성·HY 스프레드 동반 확인), "
            "저PBR 가치주/배당 → 반도체·AI → 바이오 → 피지컬 AI 순 수급 관찰"
        ),
    },
]

WY_MEMO_HISTORY = [
    (
        "2026-12-28",
        "e (약세장 2단계)",
        "현재는 단기채권, 장기채권 그리고 현금 위주로 퇴직연금을 구성하고 있고, "
        "상법개정으로 인한 수혜주의 ETF (자사주매입고배당주와 지주회사 ETF)만 아주 약간 높은 금액을(2~3%) 구성하고 있으며, "
        "반도체와 로봇을 포함한 기술 중심의 ETF는 최소 금액의 비중 (거의 없음) 만 보유하고 지켜보고 있습니다. "
        "2027년 초 시장의 조정으로 인해 채권 금리가 조정되고 유동성이 늘어나는 추세를 보고 다시 기술 중심의 ETF를 공격적으로 매수할 예정입니다. "
        "그리고 순환매를 생각하여 다른 ETF를 지켜보고 있으며, 추가로 관심 ETF 발견 시, 업데이트 할 예정입니다.",
    ),
]

CYCLE_STAGE_INFO = {
    "a": {
        "phase": "강세장 1단계 (Bull Stage 1)",
        "short": "강세장 1단계 · 회복 초입",
        "summary": "과도하게 침체된 최저점 또는 '저점'에서 중간지점으로 회복하는 구간입니다.",
        "psychology": "대단히 통찰력 있는 소수만이 상황이 좋아질 것이라고 믿을 때",
        "guide": "비관론이 남아 있을 때 저평가 우량자산·실적 회복주 분할 접근을 검토하는 구간",
        "quote": "",
        "color": "#EF4444",
    },
    "b": {
        "phase": "강세장 2단계 (Bull Stage 2)",
        "short": "강세장 2단계 · 개선 인식",
        "summary": "중간지점을 지나 최고점 또는 '고점'으로 계속 움직이는 구간입니다.",
        "psychology": "대부분의 투자자들이 개선이 실제로 일어나고 있다는 사실을 깨달을 때",
        "guide": "추세를 따라가되 밸류에이션 과열·신용 스프레드 축소 속도를 함께 점검",
        "quote": "",
        "color": "#DC2626",
    },
    "c": {
        "phase": "강세장 3단계 (Bull Stage 3 · 고점)",
        "short": "강세장 3단계 · 최고점",
        "summary": "사이클의 고점(최고점) 구간으로, 낙관론과 위험 선호가 극대화된 시점입니다.",
        "psychology": "모든 사람들이 상황이 영원히 나아질 것이라고 결론지을 때",
        "guide": "기대수익은 낮아지고 하락 리스크가 커지는 구간 → 방어적 비중 관리 및 현금 확보",
        "quote": "\"처음에는 혁신가, 그다음은 모방자, 마지막은 멍청이다.\" — 워런 버핏",
        "color": "#991B1B",
    },
    "d": {
        "phase": "약세장 1단계 (Bear Stage 1)",
        "short": "약세장 1단계 · 고점 조정",
        "summary": "고점에서 중간지점 또는 장기 평균으로 하향 조정되는 초기 구간입니다.",
        "psychology": "만연한 낙관주의에도 불구하고 몇몇 신중한 투자자들이 상황이 언제나 장밋빛일 수는 없다는 사실을 인식할 때",
        "guide": "추격 매수를 자제하고, 금리·유동성·이익 추정치의 균열 여부를 먼저 확인",
        "quote": "",
        "color": "#3B82F6",
    },
    "e": {
        "phase": "약세장 2단계 (Bear Stage 2)",
        "short": "약세장 2단계 · 악화 인식",
        "summary": "중간지점을 지나 새로운 저점으로 하향 이동이 지속되는 구간입니다.",
        "psychology": "대부분의 투자자들이 상황이 나빠지고 있음을 인식할 때",
        "guide": "성급한 몰빵 대신 채권·현금 방어를 유지하며, 유동성 반등 및 신용 스프레드 진정 신호를 대기",
        "quote": "",
        "color": "#2563EB",
    },
    "f": {
        "phase": "약세장 3단계 (Bear Stage 3 · 저점)",
        "short": "약세장 3단계 · 최저점",
        "summary": "사이클의 저점(최저점) 구간으로, 공포와 투매 심리가 극대화된 시점입니다.",
        "psychology": "모든 사람들이 상황이 더 나빠지기만 할 거라고 확신하는 때",
        "guide": "가격 대비 가치가 가장 유리해지기 쉬운 구간 → 준비된 현금으로 단계적 분할 매수 검토",
        "quote": "\"현명한 사람이 처음에 하는 일을 바보는 마지막에 한다.\"",
        "color": "#1E3A8A",
    },
    "g": {
        "phase": "회복 구간 (Recovery)",
        "short": "회복 · 저점 → 중간지점",
        "summary": "다시 저점에서 장기 평균(중간지점)으로 회복하며 새 사이클의 출발을 준비합니다.",
        "psychology": "극단적 공포가 잦아들고, 과도한 할인 가격이 점차 정상화되는 시기",
        "guide": "순유동성 확장과 하이일드 스프레드 하락 전환이 동반되는지 확인하며 주도 섹터 비중 확대",
        "quote": "",
        "color": "#0F766E",
    },
    "h": {
        "phase": "재상승 구간 (New Expansion)",
        "short": "재상승 · 중간지점 → 신고점",
        "summary": "다시 중간지점을 지나 새로운 고점으로 상향 이동을 이어가는 구간입니다.",
        "psychology": "새로운 사이클의 성장 서사와 기업 실적이 시장을 견인하는 시기",
        "guide": "핵심 성장 자산 보유를 유지하되 과열 신호(금리·신용·밸류)를 주기적으로 재점검",
        "quote": "",
        "color": "#115E59",
    },
}

# ==================== [탭 5] 주요 일정 관리 (여기만 수정하면 바로 반영) ====================
SCHEDULE_UPDATED_DATE = "2026-12-29"

SCHEDULE_SECTIONS = {
    "indicator": {
        "label": "중요지표 발표일",
        "short": "중요지표",
        "icon": "📊",
        "color": "#3730A3",
        "bg": "#EEF2FF",
        "border": "#C7D2FE",
    },
    "rate": {
        "label": "금리결정일",
        "short": "금리결정",
        "icon": "🏦",
        "color": "#B91C1C",
        "bg": "#FEF2F2",
        "border": "#FECACA",
    },
    "ir": {
        "label": "중요기업 IR / 실적",
        "short": "기업 IR",
        "icon": "🏢",
        "color": "#0F766E",
        "bg": "#F0FDFA",
        "border": "#99F6E4",
    },
    "dividend": {
        "label": "배당 관련 일정",
        "short": "배당",
        "icon": "💰",
        "color": "#B45309",
        "bg": "#FFFBEB",
        "border": "#FDE68A",
    },
}

# ※ 아래 기본 목록은 화면 구성 확인용 '예시' 일정입니다.
#   하단 OpenDART 자동 공시 피드에서 실제 날짜를 확인한 뒤 이곳을 수정하고 "확정"으로 변경해 사용하세요.
SCHEDULE_EVENTS = [
    {
        "date": "2026-12-30",
        "time": "",
        "section": "dividend",
        "title": "연말 결산 배당기준일 공시 확인",
        "target": "관심종목 · 국내 고배당주",
        "detail": "선배당·후투자 적용 종목은 기준일이 연초로 다를 수 있어 DART/KIND 공시 확인 필요",
        "status": "예시",
        "url": "",
    },
    {
        "date": "2027-01-08",
        "time": "",
        "section": "indicator",
        "title": "미국 비농업 고용보고서 (NFP)",
        "target": "미국 · BLS",
        "detail": "실업률·시간당 임금 상승률과 국채금리 반응 체크 (공식 발표일 확인 후 수정)",
        "status": "예시",
        "url": "",
    },
    {
        "date": "2027-01-13",
        "time": "",
        "section": "indicator",
        "title": "미국 소비자물가지수 (CPI)",
        "target": "미국 · BLS",
        "detail": "헤드라인·근원 CPI 추이 확인 (공식 발표일 확인 후 수정)",
        "status": "예시",
        "url": "",
    },
    {
        "date": "2027-01-14",
        "time": "",
        "section": "rate",
        "title": "한국은행 금융통화위원회 기준금리 결정",
        "target": "한국은행 (BOK)",
        "detail": "금리 결정 및 포워드가이던스 점검 (한은 연간 일정 확인 후 수정)",
        "status": "예시",
        "url": "",
    },
    {
        "date": "2027-01-27",
        "time": "",
        "section": "rate",
        "title": "미국 연준 FOMC 기준금리 결정",
        "target": "미국 연준 (Fed)",
        "detail": "성명서·기자회견 및 QT/유동성 언급 확인 (Fed 공식 일정 확인 후 수정)",
        "status": "예시",
        "url": "",
    },
    {
        "date": "2027-01-28",
        "time": "",
        "section": "ir",
        "title": "삼성전자 실적발표 · IR 콘퍼런스콜",
        "target": "삼성전자 (005930)",
        "detail": "반도체 부문 이익·HBM 출하·CAPEX 가이던스 점검 (확정 공시 후 날짜 수정)",
        "status": "예시",
        "url": "",
    },
    {
        "date": "2027-01-29",
        "time": "",
        "section": "indicator",
        "title": "미국 개인소비지출 (PCE) 물가지수",
        "target": "미국 · BEA",
        "detail": "연준 선호 물가지표 추이 확인 (공식 발표일 확인 후 수정)",
        "status": "예시",
        "url": "",
    },
    {
        "date": "2027-02-04",
        "time": "",
        "section": "ir",
        "title": "관심종목 실적발표 · IR 일정 점검 (1차)",
        "target": "SK텔레콤 · 현대위아 · 삼성전기",
        "detail": "종목별 확정 IR 일정 확인 시 개별 항목으로 분리 등록",
        "status": "예시",
        "url": "",
    },
    {
        "date": "2027-02-09",
        "time": "",
        "section": "ir",
        "title": "관심종목 실적발표 · IR 일정 점검 (2차)",
        "target": "셀트리온 · LS · 경방",
        "detail": "종목별 확정 IR 일정 및 주주환원 공시 확인 후 날짜 수정",
        "status": "예시",
        "url": "",
    },
    {
        "date": "2027-02-12",
        "time": "",
        "section": "ir",
        "title": "코스피·코스닥 Top 10 주요 기업 실적/IR 점검",
        "target": "KOSPI · KOSDAQ Top 10",
        "detail": "실적 발표 시즌 주요 대형주 가이던스·수급 영향 점검",
        "status": "예시",
        "url": "",
    },
    {
        "date": "2027-02-25",
        "time": "",
        "section": "rate",
        "title": "한국은행 금융통화위원회 기준금리 결정",
        "target": "한국은행 (BOK)",
        "detail": "수정 경제전망 포함 여부 체크 (한은 연간 일정 확인 후 수정)",
        "status": "예시",
        "url": "",
    },
    {
        "date": "2027-03-31",
        "time": "",
        "section": "dividend",
        "title": "1분기 분기배당 기준일 · 결산배당 지급 점검",
        "target": "관심종목 · 배당 ETF",
        "detail": "주총 확정 배당금 및 지급일 공시 확인 후 업데이트",
        "status": "예시",
        "url": "",
    },
    {
        "date": "2027-11-30",
        "time": "",
        "section": "dividend",
        "title": "TIGER 미국달러단기채권액티브 분배 기준일 참고",
        "target": "329750 · 미래에셋자산운용",
        "detail": "매년 11월 마지막 영업일 기준(통상 12월 초 지급) · 2027년 공지 확인 필요",
        "status": "예시",
        "url": "",
    },
]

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
if "state_kr_liq_period" not in st.session_state:
    st.session_state["state_kr_liq_period"] = "5년"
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
if "state_cycle_focus" not in st.session_state:
    pt_init = CURRENT_CYCLE_POINT.lower()
    st.session_state["state_cycle_focus"] = pt_init if pt_init in CYCLE_STAGE_INFO else "e"
if "state_sched_filter" not in st.session_state:
    st.session_state["state_sched_filter"] = "전체"
if "state_sched_upcoming" not in st.session_state:
    st.session_state["state_sched_upcoming"] = True
if "state_dart_cat" not in st.session_state:
    st.session_state["state_dart_cat"] = "전체"
if "state_dart_grp" not in st.session_state:
    st.session_state["state_dart_grp"] = "전체"
if "state_dart_days" not in st.session_state:
    st.session_state["state_dart_days"] = "60일"

def _sync_state(widget_key, state_key):
    st.session_state[state_key] = st.session_state[widget_key]

# ==================== 기본 CSS (PC/모바일 공통 라이트 톤 보강) ====================
st.markdown(
    """
    <style>
    :root, body, .stApp {
        color-scheme: light !important;
    }

    /* 안 2: 언더라인 리포트형 상단 탭 디자인 (5개 탭 동일 가로 크기 + 중앙 정렬) */
    div[data-testid="stTabs"] [data-baseweb="tab-list"] {
        display: flex !important;
        width: 100% !important;
        gap: 10px !important;
        background-color: transparent !important;
        border-bottom: 1.5px solid #CBD5E1 !important;
        padding: 0px !important;
        margin-bottom: 16px !important;
    }
    div[data-testid="stTabs"] [data-baseweb="tab"] {
        flex: 1 1 0px !important;
        justify-content: center !important;
        height: 46px !important;
        padding: 0px 6px 8px 6px !important;
        background-color: transparent !important;
        border: none !important;
        border-bottom: 3.5px solid transparent !important;
        color: #64748B !important;
        font-size: 14.5px !important;
        font-weight: 600 !important;
        letter-spacing: -0.2px !important;
        white-space: nowrap !important;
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

    /* 큰 그룹 프레임 */
    div[class*="st-key-group_kr"],
    div[class*="st-key-group_us"],
    div[class*="st-key-group_alt"],
    div[class*="st-key-group_liq"],
    div[class*="st-key-group_sig"],
    div[class*="st-key-group_cycle"],
    div[class*="st-key-group_memo"],
    div[class*="st-key-group_sched"],
    div[class*="st-key-group_dart"] {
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
    .pill-kr-liq { background-color: #0369A1; color: #FFFFFF; }
    .pill-sig { background-color: #0F172A; color: #FFFFFF; }
    .pill-cyc { background-color: #4338CA; color: #FFFFFF; }
    .pill-memo { background-color: #1B365D; color: #FFFFFF; }
    .pill-sched { background-color: #1E293B; color: #FFFFFF; }
    .pill-dart { background-color: #0F766E; color: #FFFFFF; }

    /* 탭 4: 신호등 종합 요약 배지 & 카드 */
    .sig-summary-bar {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: flex-end;
        gap: 8px;
        font-size: 13px;
        font-weight: 600;
        color: #1E293B;
        margin-bottom: 10px;
    }
    .sig-pill {
        display: inline-flex;
        align-items: center;
        gap: 4px;
        padding: 4px 10px;
        border-radius: 999px;
        font-size: 12px;
        font-weight: 700;
        white-space: nowrap;
    }
    .sig-pill-green { background-color: #DCFCE7; color: #166534; }
    .sig-pill-yellow { background-color: #FEF3C7; color: #92400E; }
    .sig-pill-red { background-color: #FEE2E2; color: #991B1B; }
    .sig-pill-gray { background-color: #E2E8F0; color: #475569; }
    .sig-pill-verdict {
        background-color: #1B365D;
        color: #FFFFFF;
        padding: 4px 12px;
    }

    .sig-card {
        background-color: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-top: 4px solid #94A3B8;
        border-radius: 12px;
        padding: 13px 14px 11px 14px;
        box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
        min-height: 132px;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
        margin-bottom: 10px;
        box-sizing: border-box;
    }
    .sig-card-green { border-top-color: #16A34A; }
    .sig-card-yellow { border-top-color: #D97706; }
    .sig-card-red { border-top-color: #DC2626; }
    .sig-card-gray { border-top-color: #94A3B8; }
    .sig-card-head {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 6px;
        margin-bottom: 6px;
    }
    .sig-name {
        font-size: 13px;
        font-weight: 700;
        color: #1E293B;
        line-height: 1.25;
    }
    .sig-badge {
        font-size: 11px;
        font-weight: 700;
        padding: 2px 7px;
        border-radius: 999px;
        white-space: nowrap;
        flex-shrink: 0;
    }
    .sig-val-row {
        display: flex;
        align-items: baseline;
        gap: 8px;
        flex-wrap: wrap;
        margin-bottom: 6px;
    }
    .sig-val {
        font-size: 21px;
        font-weight: 800;
        color: #0F172A;
        font-variant-numeric: tabular-nums;
        line-height: 1.15;
    }
    .sig-delta {
        font-size: 12px;
        font-weight: 600;
        color: #475569;
        font-variant-numeric: tabular-nums;
    }
    .sig-foot {
        font-size: 11px;
        color: #64748B;
        line-height: 1.38;
        border-top: 1px dashed #E2E8F0;
        padding-top: 6px;
    }

    /* 탭 4: 사이클 단계 해설 & 전략 메모 카드 */
    .cycle-detail-card {
        background-color: #FFFFFF;
        border: 1px solid #CBD5E1;
        border-left: 5px solid #2563EB;
        border-radius: 12px;
        padding: 14px 16px;
        box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
        margin-top: 6px;
    }
    .cycle-detail-head {
        display: flex;
        align-items: center;
        gap: 8px;
        flex-wrap: wrap;
        margin-bottom: 8px;
    }
    .cycle-pt-chip {
        display: inline-block;
        padding: 2px 10px;
        border-radius: 999px;
        color: #FFFFFF;
        font-size: 12px;
        font-weight: 800;
    }
    .cycle-now-tag {
        display: inline-block;
        padding: 2px 8px;
        border-radius: 6px;
        background-color: #EFF6FF;
        color: #1D4ED8;
        border: 1px solid #BFDBFE;
        font-size: 11px;
        font-weight: 700;
    }
    .cycle-detail-title {
        font-size: 15px;
        font-weight: 800;
        color: #0F172A;
    }
    .cycle-detail-row {
        font-size: 13px;
        color: #334155;
        line-height: 1.55;
        margin-bottom: 7px;
    }
    .cycle-detail-label {
        font-weight: 700;
        color: #1B365D;
    }
    .cycle-quote {
        margin-top: 8px;
        padding: 8px 11px;
        background-color: #F8FAFC;
        border-left: 3px solid #64748B;
        border-radius: 6px;
        font-size: 12.5px;
        color: #334155;
        font-style: italic;
    }
    .memo-card {
        background-color: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-left: 4px solid #1B365D;
        border-radius: 12px;
        padding: 14px 16px;
        box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
        min-height: 118px;
        height: 100%;
        box-sizing: border-box;
        margin-bottom: 8px;
    }
    .memo-card-title {
        font-size: 13.5px;
        font-weight: 800;
        color: #1B365D;
        margin-bottom: 6px;
    }
    .memo-card-body {
        font-size: 13.5px;
        color: #334155;
        line-height: 1.62;
    }
    .memo-hist-item {
        background-color: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 10px;
        padding: 10px 14px;
        margin-bottom: 8px;
        font-size: 13px;
        color: #334155;
        line-height: 1.6;
    }
    .memo-hist-meta {
        font-size: 12px;
        font-weight: 700;
        color: #1B365D;
        margin-bottom: 4px;
    }

    /* 탭 5: 주요 일정 (섹션별 색상 카드 & 월별 헤더) */
    .sched-summary-bar {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: flex-end;
        gap: 7px;
        margin-bottom: 10px;
    }
    .sched-legend-pill {
        display: inline-flex;
        align-items: center;
        gap: 4px;
        padding: 4px 10px;
        border-radius: 999px;
        font-size: 12px;
        font-weight: 700;
        white-space: nowrap;
        border: 1px solid transparent;
    }
    .sched-month-hdr {
        display: flex;
        align-items: center;
        justify-content: space-between;
        font-size: 14.5px;
        font-weight: 800;
        color: #1B365D;
        border-bottom: 2px solid #CBD5E1;
        padding: 6px 4px 5px 4px;
        margin: 14px 0 10px 0;
    }
    .sched-month-cnt {
        font-size: 12px;
        font-weight: 600;
        color: #64748B;
    }
    .sched-card {
        background-color: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-left: 5px solid #3730A3;
        border-radius: 12px;
        padding: 12px 14px 11px 14px;
        box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
        margin-bottom: 10px;
        box-sizing: border-box;
    }
    .sched-card-past {
        opacity: 0.65;
        background-color: #F8FAFC;
    }
    .sched-card-top {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 6px;
        flex-wrap: wrap;
        margin-bottom: 6px;
    }
    .sched-cat-badge {
        display: inline-flex;
        align-items: center;
        gap: 4px;
        font-size: 11px;
        font-weight: 700;
        padding: 2px 8px;
        border-radius: 999px;
        white-space: nowrap;
    }
    .sched-right-badges {
        display: inline-flex;
        align-items: center;
        gap: 5px;
        flex-wrap: wrap;
    }
    .sched-dday {
        display: inline-block;
        font-size: 11px;
        font-weight: 800;
        padding: 2px 8px;
        border-radius: 999px;
        font-variant-numeric: tabular-nums;
        white-space: nowrap;
    }
    .dday-today { background-color: #DC2626; color: #FFFFFF; }
    .dday-soon  { background-color: #1B365D; color: #FFFFFF; }
    .dday-later { background-color: #E2E8F0; color: #334155; }
    .dday-past  { background-color: #F1F5F9; color: #94A3B8; }
    .sched-status {
        font-size: 10.5px;
        font-weight: 700;
        padding: 2px 7px;
        border-radius: 6px;
        white-space: nowrap;
    }
    .st-confirmed { background-color: #DCFCE7; color: #166534; }
    .st-expected  { background-color: #FEF3C7; color: #92400E; }
    .st-example   { background-color: #F1F5F9; color: #475569; border: 1px solid #CBD5E1; }
    .sched-date-line {
        font-size: 12px;
        font-weight: 700;
        color: #475569;
        font-variant-numeric: tabular-nums;
        margin-bottom: 3px;
    }
    .sched-title {
        font-size: 14px;
        font-weight: 800;
        color: #0F172A;
        line-height: 1.35;
        margin-bottom: 4px;
    }
    .sched-target {
        font-size: 12px;
        font-weight: 600;
        color: #334155;
        margin-bottom: 3px;
    }
    .sched-detail {
        font-size: 12px;
        color: #64748B;
        line-height: 1.48;
    }
    .sched-link {
        display: inline-block;
        margin-top: 5px;
        font-size: 11.5px;
        font-weight: 600;
        color: #2563EB !important;
        text-decoration: none !important;
    }
    .sched-link:hover {
        text-decoration: underline !important;
    }

    /* 탭 5 하단: OpenDART 자동 공시 피드 */
    .dart-grp-tag {
        display: inline-block;
        font-size: 10.5px;
        font-weight: 600;
        padding: 1px 6px;
        border-radius: 5px;
        background-color: #F1F5F9;
        color: #475569;
        border: 1px solid #E2E8F0;
        margin-left: 4px;
        white-space: nowrap;
    }
    .dart-link {
        color: #0F172A !important;
        text-decoration: none !important;
        font-weight: 600;
    }
    .dart-link:hover {
        color: #0F766E !important;
        text-decoration: underline !important;
    }
    .dart-mob-card {
        background-color: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-left: 4px solid #0F766E;
        border-radius: 10px;
        padding: 9px 11px;
        margin-bottom: 7px;
        box-shadow: 0 1px 4px rgba(15, 23, 42, 0.03);
    }
    .dart-mob-top {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 6px;
        margin-bottom: 4px;
        flex-wrap: wrap;
    }
    .dart-mob-date {
        font-size: 11px;
        font-weight: 700;
        color: #64748B;
        font-variant-numeric: tabular-nums;
    }
    .dart-mob-corp {
        font-size: 12px;
        font-weight: 700;
        color: #1B365D;
        margin-bottom: 3px;
    }
    .dart-mob-title {
        font-size: 12.5px;
        line-height: 1.4;
    }

    /* 강화된 커스텀 ETF / 재무제표 / 리포트 / DART 테이블 스타일 */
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
    table.dart-table tbody td.col-title {
        text-align: left;
        padding-left: 10px;
        white-space: normal;
        line-height: 1.4;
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

    .hold-wrap {
    display: inline-flex;
    flex-direction: column;
    align-items: center;
    gap: 3px;
    min-width: 48px;
    vertical-align: middle;
    }
    .hold-num {
        font-size: 12px;
        font-weight: 700;
        line-height: 1.15;
        font-variant-numeric: tabular-nums;
        padding: 1px 6px;
        border-radius: 5px;
    }
    .hold-num-high { background-color: #DCFCE7; color: #166534; }
    .hold-num-mid  { background-color: #FEF3C7; color: #92400E; }
    .hold-num-low  { background-color: #FFEDD5; color: #9A3412; }
    .hold-bar-bg {
        width: 48px;
        height: 5px;
        background-color: #E2E8F0;
        border-radius: 999px;
        overflow: hidden;
    }
    .hold-bar-fill {
        height: 100%;
        border-radius: 999px;
    }
    .hold-high { background-color: #16A34A; }   /* 10% 이상: 녹색 */
    .hold-mid  { background-color: #EAB308; }   /* 5% 이상: 노랑 */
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
        div[data-testid="stTabs"] [data-baseweb="tab-list"] {
            gap: 2px !important;
            margin-bottom: 12px !important;
            overflow-x: auto !important;
        }
        div[data-testid="stTabs"] [data-baseweb="tab"] {
            height: 38px !important;
            padding: 0px 2px 5px 2px !important;
            font-size: 11px !important;
            white-space: nowrap !important;
        }
        div[class*="st-key-group_kr"],
        div[class*="st-key-group_us"],
        div[class*="st-key-group_alt"],
        div[class*="st-key-group_liq"],
        div[class*="st-key-group_sig"],
        div[class*="st-key-group_cycle"],
        div[class*="st-key-group_memo"],
        div[class*="st-key-group_sched"],
        div[class*="st-key-group_dart"] {
            padding: 12px 10px 10px 10px !important;
            border-radius: 14px !important;
            margin-bottom: 12px !important;
        }
        .pill-badge {
            font-size: 12.5px !important;
            padding: 4px 11px !important;
            margin-bottom: 8px !important;
        }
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
        div[class*="st-key-mob_3col"] [data-testid="stMetricValue"] { font-size: 14.5px !important; }
        div[class*="st-key-mob_3col"] [data-testid="stMetricLabel"] { font-size: 11px !important; }
        div[class*="st-key-mob_3col"] [data-testid="stMetricDelta"] { font-size: 11px !important; }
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
        div[class*="st-key-liq_box"] [data-testid="stMetricLabel"] { font-size: 11.5px !important; }
        div[class*="st-key-kr_box"] [data-testid="stMetricDelta"],
        div[class*="st-key-us_box"] [data-testid="stMetricDelta"],
        div[class*="st-key-alt_box"] [data-testid="stMetricDelta"],
        div[class*="st-key-liq_box"] [data-testid="stMetricDelta"] { font-size: 11.5px !important; }
        div[class*="st-key-kr_box"] [data-testid="stCaptionContainer"],
        div[class*="st-key-us_box"] [data-testid="stCaptionContainer"],
        div[class*="st-key-alt_box"] [data-testid="stCaptionContainer"],
        div[class*="st-key-liq_box"] [data-testid="stCaptionContainer"] {
            font-size: 10.5px !important;
            line-height: 1.3 !important;
        }
        div[class*="st-key-stk_metric"] { padding: 8px 10px !important; }
        div[class*="st-key-stk_metric"] [data-testid="stMetricValue"] { font-size: 16.5px !important; }
        div[class*="st-key-stk_metric"] [data-testid="stMetricLabel"] { font-size: 11px !important; }
        div[class*="st-key-stk_metric"] [data-testid="stMetricDelta"] { font-size: 10.5px !important; }
        div[class*="st-key-sub_card_box"] { padding: 12px 10px !important; margin-bottom: 10px !important; }
        .sig-summary-bar { justify-content: flex-start !important; gap: 5px !important; }
        .sig-pill { font-size: 11px !important; padding: 3px 8px !important; }
        .sig-card { padding: 10px 10px 8px 10px !important; min-height: 122px !important; margin-bottom: 8px !important; }
        .sig-name { font-size: 11.5px !important; }
        .sig-badge { font-size: 10px !important; padding: 1px 6px !important; }
        .sig-val { font-size: 17px !important; }
        .sig-delta { font-size: 10.5px !important; }
        .sig-foot { font-size: 10px !important; }
        .cycle-detail-card { padding: 11px 12px !important; }
        .cycle-detail-row { font-size: 12px !important; }
        .memo-card { padding: 11px 12px !important; min-height: auto !important; }
        .memo-card-title { font-size: 12.5px !important; }
        .memo-card-body { font-size: 12.5px !important; }
        .sched-summary-bar { justify-content: flex-start !important; gap: 5px !important; }
        .sched-legend-pill { font-size: 10.5px !important; padding: 3px 8px !important; }
        .sched-month-hdr { font-size: 13.5px !important; margin: 10px 0 8px 0 !important; }
        .sched-card { padding: 10px 11px 9px 11px !important; margin-bottom: 8px !important; }
        .sched-title { font-size: 13px !important; }
        .sched-target, .sched-detail { font-size: 11.5px !important; }
        table.etf-mob-table { font-size: 11px !important; }
        table.etf-mob-table thead th { padding: 6px 3px !important; font-size: 11px !important; }
        table.etf-mob-table thead th.th-group { padding: 4px 4px !important; font-size: 11px !important; }
        table.etf-mob-table thead th.th-sub { padding: 4px 3px !important; font-size: 10.5px !important; }
        table.etf-mob-table thead tr:first-child th:first-child { padding-left: 7px !important; }
        table.etf-mob-table tbody td { padding: 6px 3px !important; }
        table.etf-mob-table tbody td.col-name {
            padding-left: 7px !important;
            white-space: normal !important;
            line-height: 1.25 !important;
            min-width: 96px !important;
            max-width: 118px !important;
            word-break: keep-all !important;
            font-size: 11px !important;
        }
        table.etf-mob-table tbody td.col-price { padding-right: 4px !important; font-size: 11px !important; }
        table.etf-mob-table .ret-badge { min-width: 46px !important; padding: 2px 3px !important; font-size: 10.5px !important; }
        table.etf-mob-table .hold-wrap { min-width: 36px !important; gap: 2px !important; }
        table.etf-mob-table .hold-num { font-size: 10px !important; padding: 1px 4px !important; }
        table.etf-mob-table .hold-bar-bg { width: 34px !important; height: 4px !important; }
        table.fin-mob-table { font-size: 10.5px !important; }
        table.fin-mob-table thead th { padding: 6px 3px !important; font-size: 10.5px !important; }
        table.fin-mob-table thead tr:first-child th:first-child { padding-left: 6px !important; }
        table.fin-mob-table tbody td { padding: 6px 3px !important; }
        table.fin-mob-table tbody td.col-name { padding-left: 6px !important; font-size: 10.5px !important; }
        table.rep-mob-table thead th { padding: 6px 4px !important; font-size: 10.5px !important; }
        table.rep-mob-table tbody td { padding: 6px 4px !important; font-size: 10.5px !important; }
        table.rep-mob-table .rep-date,
        table.rep-mob-table .rep-broker,
        table.rep-mob-table .rep-link { font-size: 10.5px !important; }
        </style>
        """,
        unsafe_allow_html=True,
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
    st.write("상단 5개 탭을 눌러 화면을 전환할 수 있습니다. 데이터는 **5분마다 자동으로** 업데이트됩니다.")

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

def filter_since(s, cutoff_dt):
    empty_s = pd.Series(dtype=float, index=pd.DatetimeIndex([]))
    if s is None or s.empty or not isinstance(s.index, pd.DatetimeIndex):
        return empty_s
    return s[s.index >= cutoff_dt]

def _get_secret_value(secret_name):
    try:
        key = st.secrets.get(secret_name, "")
        if key:
            return str(key).strip().strip('"').strip("'")
    except Exception:
        pass
    env_key = os.environ.get(secret_name, "")
    return env_key.strip().strip('"').strip("'") if env_key else ""

def get_fred_api_key():
    return _get_secret_value("FRED_API_KEY")

def get_opendart_api_key():
    return _get_secret_value("OPENDART_API_KEY")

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

@st.cache_data(ttl=1800, show_spinner=False)
def _load_liquidity_data_cached(api_key):
    empty_s = pd.Series(dtype=float, index=pd.DatetimeIndex([]))
    series_map = {
        "walcl": ("WALCL", "2019-01-01"),
        "tga": ("WTREGEN", "2019-01-01"),
        "rrp": ("RRPONTSYD", "2019-01-01"),
        "m2": ("M2SL", "2019-01-01"),
        "m1": ("M1SL", "2019-01-01"),
        "hy": ("BAMLH0A0HYM2", "2019-01-01"),
        "nfci": ("NFCI", "2019-01-01"),
        "kr10y": ("IRLTLT01KRM156N", "2024-01-01"),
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

    m2_yoy = (m2.pct_change(12) * 100).dropna() if len(m2) > 12 else empty_s
    m1_m2 = empty_s
    if not m1.empty and not m2.empty:
        df_m = pd.DataFrame({"m1": m1, "m2": m2}).dropna()
        df_m = df_m[df_m.index >= pd.Timestamp("2020-05-01")]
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

# ==================== [탭 5 하단 전용] OpenDART 자동 공시 피드 ====================
@st.cache_data(ttl=86400, show_spinner=False)
def fetch_dart_corp_codes_cached(api_key):
    if not api_key:
        return {}, "API 키 미설정"

    def _parse_zip_bytes(raw_bytes):
        mapping = {}
        with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
            xml_names = [n for n in zf.namelist() if n.lower().endswith(".xml")]
            if not xml_names:
                return {}, "고유번호 ZIP 내 XML 없음"
            with zf.open(xml_names[0]) as xf:
                root = ET.parse(xf).getroot()
                for item in root.findall("list"):
                    sc = (item.findtext("stock_code") or "").strip()
                    cc = (item.findtext("corp_code") or "").strip()
                    cn = (item.findtext("corp_name") or "").strip()
                    if len(sc) == 6 and sc.isdigit() and cc:
                        mapping[sc] = {"corp_code": cc, "corp_name": cn}
        return mapping, None

    # 1) 저장소에 수동 업로드한 ZIP 파일이 있으면 다운로드 없이 우선 사용
    for local_path in ("assets/corpCode.zip", "corpCode.zip"):
        if os.path.exists(local_path):
            try:
                with open(local_path, "rb") as f:
                    raw = f.read()
                if raw.startswith(b"PK"):
                    return _parse_zip_bytes(raw)
                return {}, f"로컬 파일({local_path})이 올바른 ZIP이 아닙니다"
            except Exception as e:
                return {}, f"로컬 파일({local_path}) 읽기 오류: {str(e)[:50]}"

    # 2) OpenDART 서버에서 직접 다운로드 (헤더 추가 + 연결 10초 / 수신 45초 + 1회 재시도)
    url = "https://opendart.fss.or.kr/api/corpCode.xml"
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "Accept": "*/*",
    }
    last_err = "알 수 없는 오류"
    for _ in range(2):
        try:
            res = requests.get(
                url,
                params={"crtfc_key": api_key},
                headers=headers,
                timeout=(10, 45),
            )
            if res.status_code != 200:
                last_err = f"HTTP {res.status_code}"
                continue
            content = res.content
            if not content.startswith(b"PK"):
                err_text = content.decode("utf-8", errors="ignore")
                msg = "인증키/응답 오류"
                try:
                    root_err = ET.fromstring(err_text)
                    s = root_err.findtext("status")
                    m = root_err.findtext("message")
                    if m:
                        msg = f"[{s}] {m}" if s else m
                except Exception:
                    pass
                return {}, msg.replace(api_key, "***")[:80]
            return _parse_zip_bytes(content)
        except requests.exceptions.ConnectTimeout:
            last_err = "연결 시간 초과 (해외 서버 접속 지연 또는 차단 가능)"
        except requests.exceptions.ReadTimeout:
            last_err = "파일 수신 시간 초과 (45초 초과)"
        except Exception as e:
            last_err = str(e).replace(api_key, "***")[:60]

    return {}, last_err

@st.cache_data(ttl=86400, show_spinner=False)
def fetch_market_top10_cached(market="KOSPI"):
    url = f"https://m.stock.naver.com/api/stocks/marketValue/{market}?page=1&pageSize=15"
    headers = {"User-Agent": "Mozilla/5.0"}
    out = []
    try:
        res = requests.get(url, headers=headers, timeout=5)
        if res.status_code == 200:
            data = res.json()
            stocks = data.get("stocks") or []
            for s in stocks:
                code = str(s.get("itemCode", "")).strip()
                name = str(s.get("stockName", "")).strip()
                if len(code) == 6 and code.isdigit() and name:
                    out.append((name, code))
    except Exception:
        pass
    return out

def classify_dart_disclosure(title):
    t = str(title or "")
    t_up = t.upper()
    if any(kw in t for kw in ("현금ㆍ현물배당", "현금·현물배당", "배당결정", "배당 결정", "주주명부폐쇄", "배당기준일")):
        return "dividend"
    if re.search(r"(?<![A-Za-z])IR(?![A-Za-z])", t_up) or any(
        kw in t for kw in ("기업설명회", "설명회", "잠정실적", "결산실적", "매출액또는손익구조", "실적")
    ):
        return "ir"
    if any(kw in t for kw in ("배당", "자기주식", "주주환원", "기업가치제고", "밸류업")):
        return "dividend"
    return None

def build_dart_target_list(corp_map):
    merged = {}

    def _add(name, stock_code, group_label):
        info = corp_map.get(stock_code)
        if not info:
            return False
        cc = info["corp_code"]
        if cc not in merged:
            merged[cc] = {
                "corp_code": cc,
                "name": name or info["corp_name"],
                "stock_code": stock_code,
                "groups": [],
            }
        if group_label not in merged[cc]["groups"]:
            merged[cc]["groups"].append(group_label)
        return True

    # 1) 관심종목 (우선주는 OpenDART 보통주 고유번호와 분리되어 있지 않아 보통주 기준으로 조회됨)
    for name, sym in WATCHLIST_STOCKS.items():
        code = sym.replace(".KS", "").replace(".KQ", "")
        _add(name, code, "관심종목")

    # 2) 수동 추가 기업
    for name, code in EXTRA_DART_STOCKS:
        _add(name, str(code).strip(), "관심종목")

    # 3) 코스피·코스닥 시가총액 Top 10 (네이버 금융 기준 자동 조회)
    top_notes = []
    for market_code, group_label in (("KOSPI", "코스피 Top10"), ("KOSDAQ", "코스닥 Top10")):
        raw_top = fetch_market_top10_cached(market_code)
        if not raw_top:
            top_notes.append(f"{group_label} 자동 조회 실패")
            continue
        added_cc = set()
        for name, code in raw_top:
            info = corp_map.get(code)
            if not info:
                continue
            cc = info["corp_code"]
            if cc in added_cc:
                continue
            _add(name, code, group_label)
            added_cc.add(cc)
            if len(added_cc) >= 10:
                break

    targets_tuple = tuple(
        (v["corp_code"], v["name"], tuple(v["groups"]))
        for v in merged.values()
    )
    return targets_tuple, top_notes

@st.cache_data(ttl=3600, show_spinner=False)
def fetch_dart_feed_cached(api_key, targets_tuple, bgn_de, end_de):
    if not api_key or not targets_tuple:
        return [], []

    url = "https://opendart.fss.or.kr/api/list.json"
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
    }

    def _fetch_one(corp_code, disp_name, groups_tuple, p_ty):
        params = {
            "crtfc_key": api_key,
            "corp_code": corp_code,
            "bgn_de": bgn_de,
            "end_de": end_de,
            "pblntf_ty": p_ty,
            "page_count": 100,
        }
        try:
            res = requests.get(url, params=params, headers=headers, timeout=(10, 15))
            if res.status_code != 200:
                return [], f"{disp_name}({p_ty}): HTTP {res.status_code}"
            data = res.json()
            status = str(data.get("status", ""))
            if status == "013":  # 조회된 데이터 없음
                return [], None
            if status != "000":
                msg = str(data.get("message", "응답 오류")).replace(api_key, "***")
                return [], f"{disp_name}({p_ty}): [{status}] {msg[:40]}"
            rows = []
            for item in data.get("list") or []:
                title = str(item.get("report_nm", "")).strip()
                cat = classify_dart_disclosure(title)
                if not cat:
                    continue
                rcp_no = str(item.get("rcept_no", "")).strip()
                rcp_dt = str(item.get("rcept_dt", "")).strip()
                if not rcp_no or len(rcp_dt) != 8:
                    continue
                rows.append({
                    "rcept_no": rcp_no,
                    "rcept_dt": rcp_dt,
                    "corp_name": disp_name,
                    "groups": list(groups_tuple),
                    "cat": cat,
                    "title": title,
                    "url": f"https://dart.fss.or.kr/dsaf001/main.do?rcpNo={rcp_no}",
                    "p_ty": "거래소공시" if p_ty == "I" else "주요사항",
                })
            return rows, None
        except requests.exceptions.ConnectTimeout:
            return [], f"{disp_name}({p_ty}): 연결 시간 초과"
        except requests.exceptions.ReadTimeout:
            return [], f"{disp_name}({p_ty}): 응답 시간 초과"
        except Exception as e:
            return [], f"{disp_name}({p_ty}): {str(e).replace(api_key, '***')[:40]}"

    all_rows = []
    errors = []
    seen_rcp = set()
    # 거래소공시(I: 공정공시·수시공시) + 주요사항보고서(B: 자기주식 등) 병렬 조회
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = [
            ex.submit(_fetch_one, cc, nm, grps, p_ty)
            for cc, nm, grps in targets_tuple
            for p_ty in ("I", "B")
        ]
        for fut in futs:
            rows, err = fut.result()
            if err:
                errors.append(err)
            for r in rows:
                if r["rcept_no"] not in seen_rcp:
                    seen_rcp.add(r["rcept_no"])
                    all_rows.append(r)

    all_rows.sort(key=lambda x: (x["rcept_dt"], x["rcept_no"]), reverse=True)
    return all_rows, errors

@st.cache_data(ttl=300, show_spinner=False)
def _read_dart_json_cached(feed_path, file_mtime):
    try:
        with open(feed_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        targets = tuple(
            (t["corp_code"], t["name"], tuple(t.get("groups", [])))
            for t in data.get("targets", [])
        )
        return {
            "rows": data.get("rows", []),
            "targets": targets,
            "corp_err": None,
            "top_notes": data.get("top_notes", []),
            "errors": data.get("errors", []),
            "updated_at": data.get("updated_at", "-"),
        }
    except Exception as e:
        return {
            "rows": [],
            "targets": (),
            "corp_err": f"JSON 읽기 오류: {str(e)[:60]}",
            "top_notes": [],
            "errors": [],
            "updated_at": "-",
        }

@st.cache_data(ttl=300, show_spinner=False)
def _read_dart_json_cached(feed_path, file_mtime):
    try:
        with open(feed_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        targets = tuple(
            (t["corp_code"], t["name"], tuple(t.get("groups", [])))
            for t in data.get("targets", [])
        )
        return {
            "rows": data.get("rows", []),
            "targets": targets,
            "corp_err": None,
            "top_notes": data.get("top_notes", []),
            "errors": data.get("errors", []),
            "updated_at": data.get("updated_at", "-"),
        }
    except Exception as e:
        return {
            "rows": [],
            "targets": (),
            "corp_err": f"JSON 읽기 오류: {str(e)[:60]}",
            "top_notes": [],
            "errors": [],
            "updated_at": "-",
        }

def load_dart_feed_bundle(feed_path="assets/dart_feed.json"):
    if not os.path.exists(feed_path):
        return {
            "rows": [],
            "targets": (),
            "corp_err": "assets/dart_feed.json 파일이 없습니다.",
            "top_notes": [],
            "errors": [],
            "updated_at": "-",
        }
    return _read_dart_json_cached(feed_path, os.path.getmtime(feed_path))

@st.cache_data(ttl=300, show_spinner=False)
def _read_kr_liq_json_cached(json_path, file_mtime):
    try:
        with open(json_path, "r", encoding="utf-8") as f:
            return json.load(f), None
    except Exception as e:
        return None, f"JSON 읽기 오류: {str(e)[:60]}"


def load_kr_liq_bundle(json_path="assets/kr_liquidity.json"):
    if not os.path.exists(json_path):
        return None, None
    return _read_kr_liq_json_cached(json_path, os.path.getmtime(json_path))

def _to_dt_series(items):
    if not items:
        return pd.Series(dtype=float, index=pd.DatetimeIndex([]))
    df = pd.DataFrame(items)
    if "date" not in df.columns or "value" not in df.columns:
        return pd.Series(dtype=float, index=pd.DatetimeIndex([]))
    s = pd.Series(
        pd.to_numeric(df["value"], errors="coerce").values,
        index=pd.to_datetime(df["date"], errors="coerce"),
    )
    s = s[s.index.notna()].dropna()
    return s.sort_index()[~s.index.duplicated(keep="last")]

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

def fmt_hold_cell(weight, scale_max=15.0):
    if weight is None or pd.isna(weight) or float(weight) <= 0:
        return "<span class='ret-na'>-</span>"
    w = float(weight)
    num_txt = f"{w:.2f}".rstrip("0").rstrip(".") + "%"
    bar_pct = max(6.0, min(100.0, (w / max(scale_max, 1.0)) * 100.0))

    if w >= 10:
        num_cls, bar_cls = "hold-num-high", "hold-high"
    elif w >= 5:
        num_cls, bar_cls = "hold-num-mid", "hold-mid"
    else:
        num_cls, bar_cls = "hold-num-low", "hold-low"

    return (
        f"<div class='hold-wrap' title='보유 비중 약 {num_txt}'>"
        f"<span class='hold-num {num_cls}'>{num_txt}</span>"
        f"<div class='hold-bar-bg'><div class='hold-bar-fill {bar_cls}' style='width:{bar_pct:.1f}%;'></div></div>"
        f"</div>"
    )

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
    max_w = max([float(r["weight"] or 0) for r in rows] + [1.0])
    rows_html = []
    if mobile_view:
        for r in rows:
            safe_name = html.escape(str(r["name"]))
            rows_html.append(
                f"<tr>"
                f"<td class='col-name'>{safe_name}</td>"
                f"<td class='col-price'>{r['price_str']}</td>"
                f"<td>{fmt_ret_badge(r['r1d'])}</td>"
                f"<td>{fmt_ret_badge(r['r1m'])}</td>"
                f"<td>{fmt_ret_badge(r['r6m'])}</td>"
                f"<td>{fmt_hold_cell(r['weight'], max_w)}</td>"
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
            "<th rowspan='2'>비</th>"
            "</tr>"
            "<tr>"
            "<th class='th-sub'>1M</th>"
            "<th class='th-sub'>6M</th>"
            "</tr>"
            "</thead>"
            f"<tbody>{''.join(rows_html)}</tbody>"
            "</table></div>"
        )

    for r in rows:
        safe_name = html.escape(str(r["name"]))
        rows_html.append(
            f"<tr>"
            f"<td class='col-name'>{safe_name}</td>"
            f"<td class='col-code'>{r['clean_code']}</td>"
            f"<td class='col-price'>{r['price_str']}</td>"
            f"<td>{fmt_ret_badge(r['r1d'])}</td>"
            f"<td>{fmt_ret_badge(r['r1w'])}</td>"
            f"<td>{fmt_ret_badge(r['r1m'])}</td>"
            f"<td>{fmt_ret_badge(r['r6m'])}</td>"
            f"<td>{fmt_ret_badge(r['r1y'])}</td>"
            f"<td>{fmt_hold_cell(r['weight'], max_w)}</td>"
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
        "<th rowspan='2'>WY 비중</th>"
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

# ==================== [탭 4 전용] 신호등 판정 & 하워드 막스 사이클 차트 ====================
def evaluate_traffic_lights(liq, tnx_val, tnx_diff, usdkrw_val, usdkrw_pct):
    items = []

    if tnx_val is not None and not pd.isna(tnx_val):
        st_code = "green" if tnx_val < 4.5 else ("yellow" if tnx_val < 5.0 else "red")
        items.append({
            "name": "미국 10년물 국채금리",
            "value": f"{tnx_val:,.2f}%",
            "delta": f"전일 {tnx_diff:+.2f}%p" if tnx_diff is not None else "",
            "status": st_code,
            "rule": "🟢 <4.5% · 🟡 4.5~5.0% · 🔴 ≥5.0%",
            "note": "성장주 할인율 부담 체크 (Yahoo Finance)",
        })
    else:
        items.append({
            "name": "미국 10년물 국채금리",
            "value": "데이터 없음",
            "delta": "",
            "status": "gray",
            "rule": "🟢 <4.5% · 🟡 4.5~5.0% · 🔴 ≥5.0%",
            "note": "Yahoo Finance",
        })

    if usdkrw_val is not None and not pd.isna(usdkrw_val):
        st_code = "green" if usdkrw_val < 1350 else ("yellow" if usdkrw_val < 1450 else "red")
        items.append({
            "name": "원/달러 환율",
            "value": f"{usdkrw_val:,.1f}원",
            "delta": f"전일 {usdkrw_pct:+.2f}%" if usdkrw_pct is not None else "",
            "status": st_code,
            "rule": "🟢 <1,350 · 🟡 1,350~1,450 · 🔴 ≥1,450",
            "note": "국내 외국인 수급 환경 체크 (Yahoo Finance)",
        })
    else:
        items.append({
            "name": "원/달러 환율",
            "value": "데이터 없음",
            "delta": "",
            "status": "gray",
            "rule": "🟢 <1,350 · 🟡 1,350~1,450 · 🔴 ≥1,450",
            "note": "Yahoo Finance",
        })

    nl_s = liq.get("net_liq")
    if nl_s is not None and len(nl_s) >= 5 and isinstance(nl_s.index, pd.DatetimeIndex):
        nl_last = float(nl_s.iloc[-1])
        nl_chg4 = float(nl_last - nl_s.iloc[-5])
        nl_dt = nl_s.index[-1].strftime("%y.%m.%d")
        st_code = "green" if nl_chg4 > 0.05 else ("yellow" if nl_chg4 >= -0.05 else "red")
        items.append({
            "name": "연준 순유동성 (4주)",
            "value": f"${nl_last:,.2f}T",
            "delta": f"4주 {nl_chg4:+.2f}T",
            "status": st_code,
            "rule": "🟢 >+0.05T · 🟡 ±0.05T · 🔴 <-0.05T",
            "note": f"주간 ({nl_dt}) · 방향성(확장/축소)",
        })
    else:
        items.append({
            "name": "연준 순유동성 (4주)",
            "value": "데이터 없음",
            "delta": "",
            "status": "gray",
            "rule": "🟢 >+0.05T · 🟡 ±0.05T · 🔴 <-0.05T",
            "note": "FRED API 키 필요",
        })

    m2_s = liq.get("m2_yoy")
    if m2_s is not None and len(m2_s) >= 2 and isinstance(m2_s.index, pd.DatetimeIndex):
        m2_last = float(m2_s.iloc[-1])
        m2_diff = float(m2_last - m2_s.iloc[-2])
        m2_dt = m2_s.index[-1].strftime("%y.%m.%d")
        if 3.0 <= m2_last <= 8.0:
            st_code = "green"
        elif m2_last < 0.0:
            st_code = "red"
        else:
            st_code = "yellow"
        items.append({
            "name": "미국 M2 YoY",
            "value": f"{m2_last:+.2f}%",
            "delta": f"전월 {m2_diff:+.2f}%p",
            "status": st_code,
            "rule": "🟢 3~8% · 🟡 0~3% / >8% · 🔴 <0%",
            "note": f"월간 ({m2_dt}) · 순유동성 교차 확인",
        })
    else:
        items.append({
            "name": "미국 M2 YoY",
            "value": "데이터 없음",
            "delta": "",
            "status": "gray",
            "rule": "🟢 3~8% · 🟡 0~3% / >8% · 🔴 <0%",
            "note": "FRED API 키 필요",
        })

    mm_s = liq.get("m1_m2")
    if mm_s is not None and len(mm_s) >= 4 and isinstance(mm_s.index, pd.DatetimeIndex):
        mm_last = float(mm_s.iloc[-1])
        mm_chg3 = float(mm_last - mm_s.iloc[-4])
        mm_dt = mm_s.index[-1].strftime("%y.%m.%d")
        st_code = "green" if mm_chg3 >= 0.3 else ("red" if mm_chg3 <= -0.3 else "yellow")
        items.append({
            "name": "M1 / M2 비율 (3개월)",
            "value": f"{mm_last:.1f}%",
            "delta": f"3M {mm_chg3:+.2f}%p",
            "status": st_code,
            "rule": "🟢 ≥+0.3%p · 🟡 ±0.3%p · 🔴 ≤-0.3%p",
            "note": f"월간 ({mm_dt}) · 20.05 정의 변경 이후 추세",
        })
    else:
        items.append({
            "name": "M1 / M2 비율 (3개월)",
            "value": "데이터 없음",
            "delta": "",
            "status": "gray",
            "rule": "🟢 ≥+0.3%p · 🟡 ±0.3%p · 🔴 ≤-0.3%p",
            "note": "FRED API 키 필요",
        })

    hy_s = liq.get("hy")
    if hy_s is not None and len(hy_s) >= 2 and isinstance(hy_s.index, pd.DatetimeIndex):
        hy_last = float(hy_s.iloc[-1])
        hy_diff = float(hy_last - hy_s.iloc[-2])
        hy_dt = hy_s.index[-1].strftime("%y.%m.%d")
        st_code = "green" if hy_last < 3.5 else ("yellow" if hy_last < 5.0 else "red")
        items.append({
            "name": "하이일드 스프레드",
            "value": f"{hy_last:.2f}%",
            "delta": f"전일 {hy_diff:+.2f}%p",
            "status": st_code,
            "rule": "🟢 <3.5% · 🟡 3.5~5.0% · 🔴 ≥5.0%",
            "note": f"일간 ({hy_dt}) · 급등 시 역발상 관찰",
        })
    else:
        items.append({
            "name": "하이일드 스프레드",
            "value": "데이터 없음",
            "delta": "",
            "status": "gray",
            "rule": "🟢 <3.5% · 🟡 3.5~5.0% · 🔴 ≥5.0%",
            "note": "FRED API 키 필요",
        })

    nf_s = liq.get("nfci")
    if nf_s is not None and len(nf_s) >= 2 and isinstance(nf_s.index, pd.DatetimeIndex):
        nf_last = float(nf_s.iloc[-1])
        nf_diff = float(nf_last - nf_s.iloc[-2])
        nf_dt = nf_s.index[-1].strftime("%y.%m.%d")
        st_code = "green" if nf_last < -0.20 else ("yellow" if nf_last <= 0.0 else "red")
        items.append({
            "name": "금융환경지수 (NFCI)",
            "value": f"{nf_last:+.2f}",
            "delta": f"전주 {nf_diff:+.2f}",
            "status": st_code,
            "rule": "🟢 <-0.20 · 🟡 -0.20~0.0 · 🔴 >0.0",
            "note": f"주간 ({nf_dt}) · 0 미만 완화 구간",
        })
    else:
        items.append({
            "name": "금융환경지수 (NFCI)",
            "value": "데이터 없음",
            "delta": "",
            "status": "gray",
            "rule": "🟢 <-0.20 · 🟡 -0.20~0.0 · 🔴 >0.0",
            "note": "FRED API 키 필요",
        })

    sp_s = liq.get("sp500")
    if sp_s is not None and len(sp_s) >= 200 and isinstance(sp_s.index, pd.DatetimeIndex):
        sp_last = float(sp_s.iloc[-1])
        ma200 = float(sp_s.rolling(200).mean().iloc[-1])
        gap_pct = ((sp_last / ma200) - 1.0) * 100
        sp_dt = sp_s.index[-1].strftime("%y.%m.%d")
        st_code = "green" if gap_pct >= 2.0 else ("red" if gap_pct <= -2.0 else "yellow")
        items.append({
            "name": "S&P 500 200일선 이격",
            "value": f"{gap_pct:+.1f}%",
            "delta": f"200MA {ma200:,.0f}",
            "status": st_code,
            "rule": "🟢 ≥+2% · 🟡 -2~+2% · 🔴 ≤-2%",
            "note": f"일간 ({sp_dt}) · 장기 추세 필터",
        })
    else:
        items.append({
            "name": "S&P 500 200일선 이격",
            "value": "데이터 없음",
            "delta": "",
            "status": "gray",
            "rule": "🟢 ≥+2% · 🟡 -2~+2% · 🔴 ≤-2%",
            "note": "Yahoo Finance",
        })

    return items

def build_sig_card_html(item):
    st_code = item["status"]
    badge_map = {
        "green": ("🟢 우호", "sig-pill-green"),
        "yellow": ("🟡 중립", "sig-pill-yellow"),
        "red": ("🔴 경계", "sig-pill-red"),
        "gray": ("⚪ 대기", "sig-pill-gray"),
    }
    badge_txt, badge_cls = badge_map.get(st_code, badge_map["gray"])
    delta_html = f"<span class='sig-delta'>{item['delta']}</span>" if item["delta"] else ""
    return (
        f"<div class='sig-card sig-card-{st_code}'>"
        f"<div>"
        f"<div class='sig-card-head'>"
        f"<span class='sig-name'>{item['name']}</span>"
        f"<span class='sig-badge {badge_cls}'>{badge_txt}</span>"
        f"</div>"
        f"<div class='sig-val-row'>"
        f"<span class='sig-val'>{item['value']}</span>{delta_html}"
        f"</div>"
        f"</div>"
        f"<div class='sig-foot'>{item['rule']}<br>{item['note']}</div>"
        f"</div>"
    )

def build_cycle_figure(current_pt="e", focus_pt="e", mobile_view=False):
    cur = current_pt.lower() if current_pt.lower() in CYCLE_STAGE_INFO else "e"
    foc = focus_pt.lower() if focus_pt.lower() in CYCLE_STAGE_INFO else cur

    n_pts = 220
    t_min, t_max = 0.35, 9.15
    ts = [t_min + (t_max - t_min) * i / (n_pts - 1) for i in range(n_pts)]
    trend_fn = lambda t: 3.0 + 0.32 * t
    curve_fn = lambda t: trend_fn(t) - 2.3 * math.cos(t)
    y_trend = [trend_fn(t) for t in ts]

    t_peak = math.pi + 0.14
    t_trough = 2 * math.pi - 0.14

    stage_t = {
        "a": 0.30 * math.pi,
        "b": 0.72 * math.pi,
        "c": t_peak,
        "d": 1.28 * math.pi,
        "e": 1.72 * math.pi,
        "f": t_trough,
        "g": 2.30 * math.pi,
        "h": 2.75 * math.pi,
    }
    label_offsets = {
        "a": (12, 18),
        "b": (-18, -18),
        "c": (0, -24),
        "d": (20, -14),
        "e": (-20, 20),
        "f": (0, 24),
        "g": (18, 16),
        "h": (-14, -20),
    }

    fig = go.Figure()

    fig.add_vrect(x0=t_min, x1=t_peak, fillcolor="rgba(220, 38, 38, 0.045)", line_width=0, layer="below")
    fig.add_vrect(x0=t_peak, x1=t_trough, fillcolor="rgba(37, 99, 235, 0.045)", line_width=0, layer="below")
    fig.add_vrect(x0=t_trough, x1=t_max, fillcolor="rgba(15, 118, 110, 0.045)", line_width=0, layer="below")

    fig.add_vline(x=t_peak, line_dash="dot", line_color="#94A3B8", line_width=1.2)
    fig.add_vline(x=t_trough, line_dash="dot", line_color="#94A3B8", line_width=1.2)

    fig.add_trace(
        go.Scatter(
            x=ts,
            y=y_trend,
            mode="lines",
            name="장기 평균 / 중간지점",
            line=dict(color="#64748B", width=1.6, dash="dash"),
            hoverinfo="skip",
        )
    )

    bull_ts = [t for t in ts if t <= t_peak]
    bear_ts = [t for t in ts if t_peak <= t <= t_trough]
    rec_ts = [t for t in ts if t >= t_trough]

    fig.add_trace(
        go.Scatter(
            x=bull_ts, y=[curve_fn(t) for t in bull_ts],
            mode="lines", name="강세장 (a~c)",
            line=dict(color="#DC2626", width=3.2),
            hoverinfo="skip",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=bear_ts, y=[curve_fn(t) for t in bear_ts],
            mode="lines", name="약세장 (d~f)",
            line=dict(color="#2563EB", width=3.2),
            hoverinfo="skip",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=rec_ts, y=[curve_fn(t) for t in rec_ts],
            mode="lines", name="회복/재상승 (g~h)",
            line=dict(color="#0F766E", width=3.2),
            hoverinfo="skip",
        )
    )

    for k, tx in stage_t.items():
        ty = curve_fn(tx)
        meta = CYCLE_STAGE_INFO[k]
        is_cur = (k == cur)
        is_foc = (k == foc) and not is_cur

        if is_cur:
            fig.add_trace(
                go.Scatter(
                    x=[tx], y=[ty],
                    mode="markers",
                    marker=dict(
                        size=32 if not mobile_view else 26,
                        color="rgba(37, 99, 235, 0.22)",
                        line=dict(color="#1D4ED8", width=2.2),
                    ),
                    hoverinfo="skip",
                    showlegend=False,
                )
            )
        elif is_foc:
            fig.add_trace(
                go.Scatter(
                    x=[tx], y=[ty],
                    mode="markers",
                    marker=dict(
                        size=28 if not mobile_view else 23,
                        color="rgba(100, 116, 139, 0.14)",
                        line=dict(color="#475569", width=1.6),
                    ),
                    hoverinfo="skip",
                    showlegend=False,
                )
            )

        fig.add_trace(
            go.Scatter(
                x=[tx], y=[ty],
                mode="markers+text",
                marker=dict(
                    size=21 if not mobile_view else 18,
                    color=meta["color"],
                    line=dict(color="#FFFFFF", width=2),
                ),
                text=[k],
                textposition="middle center",
                textfont=dict(color="#FFFFFF", size=11 if not mobile_view else 10, family="Arial Black"),
                hovertemplate=(
                    f"<b>{k} · {meta['phase']}</b><br>"
                    f"{meta['psychology']}<extra></extra>"
                ),
                showlegend=False,
            )
        )

    cx, cy = stage_t[cur], curve_fn(stage_t[cur])
    ax_off, ay_off = label_offsets[cur]
    fig.add_annotation(
        x=cx,
        y=cy,
        text=f"<b>현재 판단 ({cur})</b>",
        showarrow=True,
        arrowhead=2,
        arrowsize=1.1,
        arrowwidth=2,
        arrowcolor="#1B365D",
        ax=ax_off * (1.8 if not mobile_view else 1.4),
        ay=ay_off * (1.8 if not mobile_view else 1.5),
        font=dict(color="#FFFFFF", size=11 if not mobile_view else 10),
        bgcolor="#1B365D",
        bordercolor="#FFFFFF",
        borderwidth=1,
        borderpad=5,
    )

    top_y = 8.05
    fig.add_annotation(x=(t_min + t_peak) / 2, y=top_y, text="<b>강세장 (Bull)</b>", showarrow=False, font=dict(color="#B91C1C", size=12 if not mobile_view else 10.5))
    fig.add_annotation(x=(t_peak + t_trough) / 2, y=top_y, text="<b>약세장 (Bear)</b>", showarrow=False, font=dict(color="#1D4ED8", size=12 if not mobile_view else 10.5))
    fig.add_annotation(x=(t_trough + t_max) / 2, y=top_y, text="<b>새 사이클</b>", showarrow=False, font=dict(color="#0F766E", size=12 if not mobile_view else 10.5))

    fig.add_annotation(
        x=4.55,
        y=trend_fn(4.55) + 0.58,
        text="장기 평균 (중간지점)",
        showarrow=False,
        font=dict(color="#475569", size=10 if not mobile_view else 9),
    )

    fig.update_layout(
        height=275 if mobile_view else 355,
        template="plotly_white",
        xaxis=dict(
            title="시간 (Time) →",
            showticklabels=False,
            showgrid=False,
            zeroline=False,
            range=[0.0, 9.5],
            fixedrange=mobile_view,
        ),
        yaxis=dict(
            title="" if mobile_view else "시장 국면 / 가격",
            showticklabels=False,
            showgrid=True,
            gridcolor="#F1F5F9",
            zeroline=False,
            range=[1.0, 8.6],
            fixedrange=mobile_view,
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left" if mobile_view else "right",
            x=0 if mobile_view else 1,
            font=dict(size=9.5 if mobile_view else 11),
        ),
        margin=dict(l=8, r=8, t=34, b=28),
    )
    return fig

# ==================== [탭 5 전용] 일정 파싱 & 카드 HTML 생성 ====================
WEEKDAYS_KR = ["월", "화", "수", "목", "금", "토", "일"]

def parse_schedule_events(events, today_dt):
    parsed = []
    for ev in events:
        raw_dt = str(ev.get("date", "")).strip()
        try:
            dt_obj = datetime.strptime(raw_dt, "%Y-%m-%d").date()
        except ValueError:
            continue
        sec_key = str(ev.get("section", "indicator")).strip()
        if sec_key not in SCHEDULE_SECTIONS:
            sec_key = "indicator"
        parsed.append({
            **ev,
            "date_obj": dt_obj,
            "section": sec_key,
            "d_days": (dt_obj - today_dt).days,
        })
    parsed.sort(key=lambda x: (x["date_obj"], str(x.get("time", "")), str(x.get("title", ""))))
    return parsed

def build_sched_card_html(ev):
    sec = SCHEDULE_SECTIONS[ev["section"]]
    dt_obj = ev["date_obj"]
    d_days = ev["d_days"]
    wday = WEEKDAYS_KR[dt_obj.weekday()]

    if d_days == 0:
        dday_txt, dday_cls = "D-Day", "dday-today"
    elif 0 < d_days <= 7:
        dday_txt, dday_cls = f"D-{d_days}", "dday-soon"
    elif d_days > 7:
        dday_txt, dday_cls = f"D-{d_days}", "dday-later"
    else:
        dday_txt, dday_cls = f"종료 ({abs(d_days)}일 전)", "dday-past"

    raw_status = str(ev.get("status", "예시")).strip()
    if raw_status == "확정":
        st_cls = "st-confirmed"
    elif raw_status == "예상":
        st_cls = "st-expected"
    else:
        st_cls = "st-example"

    time_str = str(ev.get("time", "")).strip()
    time_html = f" · {html.escape(time_str)}" if time_str else ""
    safe_title = html.escape(str(ev.get("title", "-")))
    safe_target = html.escape(str(ev.get("target", "")).strip())
    safe_detail = html.escape(str(ev.get("detail", "")).strip())
    safe_status = html.escape(raw_status)

    target_html = f"<div class='sched-target'>대상: {safe_target}</div>" if safe_target else ""
    detail_html = f"<div class='sched-detail'>{safe_detail}</div>" if safe_detail else ""

    raw_url = str(ev.get("url", "")).strip()
    link_html = ""
    if raw_url.startswith(("http://", "https://")):
        safe_url = html.escape(raw_url, quote=True)
        link_html = f"<a class='sched-link' href='{safe_url}' target='_blank' rel='noopener noreferrer'>관련 공시/발표 보기 ↗</a>"

    past_cls = " sched-card-past" if d_days < 0 else ""

    return (
        f"<div class='sched-card{past_cls}' style='border-left-color:{sec['color']};'>"
        f"<div class='sched-card-top'>"
        f"<span class='sched-cat-badge' style='background-color:{sec['bg']}; color:{sec['color']}; border:1px solid {sec['border']};'>"
        f"{sec['icon']} {sec['short']}</span>"
        f"<span class='sched-right-badges'>"
        f"<span class='sched-dday {dday_cls}'>{dday_txt}</span>"
        f"<span class='sched-status {st_cls}'>{safe_status}</span>"
        f"</span>"
        f"</div>"
        f"<div class='sched-date-line'>{dt_obj.strftime('%Y.%m.%d')} ({wday}){time_html}</div>"
        f"<div class='sched-title'>{safe_title}</div>"
        f"{target_html}"
        f"{detail_html}"
        f"{link_html}"
        f"</div>"
    )

def build_dart_feed_html(rows, mobile_view=False):
    if mobile_view:
        cards = []
        for r in rows:
            sec = SCHEDULE_SECTIONS["ir" if r["cat"] == "ir" else "dividend"]
            cat_label = "IR·실적" if r["cat"] == "ir" else "배당·환원"
            dt_fmt = f"{r['rcept_dt'][2:4]}.{r['rcept_dt'][4:6]}.{r['rcept_dt'][6:8]}"
            grp_tags = "".join(f"<span class='dart-grp-tag'>{html.escape(g)}</span>" for g in r["groups"])
            safe_corp = html.escape(r["corp_name"])
            safe_title = html.escape(r["title"])
            safe_url = html.escape(r["url"], quote=True)
            cards.append(
                f"<div class='dart-mob-card' style='border-left-color:{sec['color']};'>"
                f"<div class='dart-mob-top'>"
                f"<span class='sched-cat-badge' style='background-color:{sec['bg']}; color:{sec['color']}; border:1px solid {sec['border']};'>"
                f"{sec['icon']} {cat_label}</span>"
                f"<span class='dart-mob-date'>{dt_fmt} · {html.escape(r['p_ty'])}</span>"
                f"</div>"
                f"<div class='dart-mob-corp'>{safe_corp}{grp_tags}</div>"
                f"<div class='dart-mob-title'><a class='dart-link' href='{safe_url}' target='_blank' rel='noopener noreferrer'>{safe_title} ↗</a></div>"
                f"</div>"
            )
        return "".join(cards)

    tr_list = []
    for r in rows:
        sec = SCHEDULE_SECTIONS["ir" if r["cat"] == "ir" else "dividend"]
        cat_label = "IR·실적" if r["cat"] == "ir" else "배당·환원"
        dt_fmt = f"{r['rcept_dt'][2:4]}.{r['rcept_dt'][4:6]}.{r['rcept_dt'][6:8]}"
        grp_tags = "".join(f"<span class='dart-grp-tag'>{html.escape(g)}</span>" for g in r["groups"])
        safe_corp = html.escape(r["corp_name"])
        safe_title = html.escape(r["title"])
        safe_url = html.escape(r["url"], quote=True)
        badge_html = (
            f"<span class='sched-cat-badge' style='background-color:{sec['bg']}; color:{sec['color']}; border:1px solid {sec['border']};'>"
            f"{sec['icon']} {cat_label}</span>"
        )
        tr_list.append(
            f"<tr>"
            f"<td class='col-code'>{dt_fmt}</td>"
            f"<td class='col-name'>{safe_corp}{grp_tags}</td>"
            f"<td>{badge_html}</td>"
            f"<td class='col-code'>{html.escape(r['p_ty'])}</td>"
            f"<td class='col-title'><a class='dart-link' href='{safe_url}' target='_blank' rel='noopener noreferrer'>{safe_title} ↗</a></td>"
            f"</tr>"
        )
    return (
        "<div class='etf-table-wrap'>"
        "<table class='etf-table dart-table'>"
        "<thead><tr>"
        "<th>접수일</th>"
        "<th style='text-align:left; padding-left:12px;'>종목 (그룹)</th>"
        "<th>분류</th>"
        "<th>공시구분</th>"
        "<th style='text-align:left; padding-left:10px;'>공시 제목 (클릭 시 DART 원문)</th>"
        "</tr></thead>"
        f"<tbody>{''.join(tr_list)}</tbody>"
        "</table></div>"
    )

# ==================== 메인 대시보드 (5분마다 자동 갱신) ====================
@st.fragment(run_every="5m")
def show_dashboard(mobile_view=False):
    now_dt = datetime.now(ZoneInfo("Asia/Seoul"))
    now_kst = now_dt.strftime("%Y-%m-%d %H:%M:%S")
    today_kst = now_dt.date()

    if mobile_view:
        with st.container(key="mob_row_meta"):
            col_time, col_btn = st.columns([1.65, 1.0], vertical_alignment="center")
            with col_time:
                st.caption(f"🕒 {now_kst[5:]} (KST)")
            with col_btn:
                if st.button("🔄 새로고침", use_container_width=True):
                    st.cache_data.clear()
                    st.rerun(scope="fragment")
        tab1, tab2, tab3, tab4, tab5 = st.tabs(["📊 시장", "💼 ETF", "🔍 종목", "💡 뷰", "📅 일정"])
    else:
        col_time, col_btn = st.columns([4, 1])
        with col_time:
            st.caption(f"🕒 마지막 업데이트: {now_kst} (KST)")
        with col_btn:
            if st.button("🔄 지금 새로고침"):
                st.cache_data.clear()
                st.rerun(scope="fragment")
        tab1, tab2, tab3, tab4, tab5 = st.tabs([
            "📊 주요 시장 지표",
            "💼 관심 ETF (퇴직연금)",
            "🔍 관심종목 (개인투자)",
            "💡 투자 인사이트",
            "📅 주요 일정",
        ])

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

        BOX_HEIGHT = 210
        MOB_H_FLOW = 152
        MOB_H_CARD = 144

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


                # ==================== [시트 1] 국내 유동성 섹션 ====================
        kr_liq_periods = ["3년", "5년", "10년"]
        kr_p_idx = kr_liq_periods.index(st.session_state["state_kr_liq_period"])

        with st.container(border=True, key="group_kr_liq"):
            if mobile_view:
                st.markdown("<div class='pill-badge pill-kr-liq'>🇰🇷 국내 유동성 (Korea Liquidity)</div>", unsafe_allow_html=True)
                kr_liq_years = st.radio(
                    "국내 유동성 기간",
                    kr_liq_periods,
                    index=kr_p_idx,
                    horizontal=True,
                    label_visibility="collapsed",
                    key="tab1_kr_liq_period_mob",
                    on_change=_sync_state,
                    args=("tab1_kr_liq_period_mob", "state_kr_liq_period"),
                )
            else:
                klh1, klh2 = st.columns([3.5, 1.0])
                with klh1:
                    st.markdown("<div class='pill-badge pill-kr-liq'>🇰🇷 국내 유동성 (Korea Liquidity · ECOS / KRX / 네이버)</div>", unsafe_allow_html=True)
                with klh2:
                    kr_liq_years = st.radio(
                        "국내 유동성 기간",
                        kr_liq_periods,
                        index=kr_p_idx,
                        horizontal=True,
                        label_visibility="collapsed",
                        key="tab1_kr_liq_period_pc",
                        on_change=_sync_state,
                        args=("tab1_kr_liq_period_pc", "state_kr_liq_period"),
                    )

            kr_data, kr_err = load_kr_liq_bundle()
            if kr_err:
                st.warning(kr_err)
            elif not kr_data:
                st.info(
                    "**국내 유동성 데이터(`assets/kr_liquidity.json`)가 아직 없습니다.** "
                    "GitHub Actions의 `Update KR Liquidity Data`를 실행해 JSON을 생성해 주세요."
                )
            else:
                cards = kr_data.get("cards", [])[:5]
                if mobile_view:
                    for i in (0, 2):
                        with st.container(key=f"mob_2col_krliq_{i}"):
                            cc1, cc2 = st.columns(2)
                            for col, offset in ((cc1, 0), (cc2, 1)):
                                if i + offset < len(cards):
                                    cd = cards[i + offset]
                                    with col:
                                        with st.container(border=True, height=MOB_H_CARD, key=f"liq_box_kr{i + offset + 1}"):
                                            st.metric(
                                                cd.get("label", "-"),
                                                cd.get("value", "-"),
                                                cd.get("delta"),
                                                delta_color=cd.get("delta_color", "normal"),
                                            )
                                            st.caption(cd.get("note", ""))
                    if len(cards) >= 5:
                        cd = cards[4]
                        with st.container(border=True, height=118, key="liq_box_kr5"):
                            st.metric(
                                cd.get("label", "-"),
                                cd.get("value", "-"),
                                cd.get("delta"),
                                delta_color=cd.get("delta_color", "normal"),
                            )
                            st.caption(cd.get("note", ""))
                else:
                    cols = st.columns(5)
                    for idx, (col, cd) in enumerate(zip(cols, cards)):
                        with col:
                            with st.container(border=True, height=185, key=f"liq_box_kr{idx + 1}"):
                                st.metric(
                                    cd.get("label", "-"),
                                    cd.get("value", "-"),
                                    cd.get("delta"),
                                    delta_color=cd.get("delta_color", "normal"),
                                )
                                st.caption(cd.get("note", ""))

                st.markdown("<div style='height:8px;'></div>", unsafe_allow_html=True)
                kr_yr = {"3년": 3, "5년": 5, "10년": 10}[kr_liq_years]
                kr_cutoff = pd.Timestamp.now() - pd.DateOffset(years=kr_yr)
                kr_cfg = {"displayModeBar": False} if mobile_view else {}

                def _build_ratio_fig(series_key, line_color, label_txt, chart_h):
                    s = _to_dt_series(kr_data.get(series_key)).dropna()
                    s = s[s.index >= kr_cutoff]
                    if s.empty:
                        return None, "-"
                    mean_v = float(s.mean())
                    last_v = float(s.iloc[-1])
                    fig = go.Figure()
                    if len(s) >= 2 and s.std() > 0:
                        std_v = float(s.std())
                        fig.add_hrect(
                            y0=mean_v - std_v,
                            y1=mean_v + std_v,
                            fillcolor="rgba(148, 163, 184, 0.14)",
                            line_width=0,
                            layer="below",
                        )
                    fig.add_trace(
                        go.Scatter(
                            x=s.index,
                            y=s.values,
                            name=label_txt,
                            mode="lines",
                            line=dict(color=line_color, width=2.2),
                        )
                    )
                    fig.add_hline(
                        y=mean_v,
                        line_dash="dash",
                        line_color="#64748B",
                        line_width=1.3,
                        annotation_text=f"평균 {mean_v:.1f}%",
                        annotation_position="top left",
                        annotation_font=dict(size=10, color="#475569"),
                    )
                    fig.update_layout(
                        height=chart_h,
                        template="plotly_white",
                        hovermode="x unified",
                        showlegend=False,
                        margin=dict(l=8, r=8, t=18, b=16),
                    )
                    fig.update_yaxes(title_text="" if mobile_view else "%", fixedrange=mobile_view)
                    if mobile_view:
                        fig.update_xaxes(fixedrange=True)
                    return fig, f"현재 {last_v:.1f}% · {kr_liq_years} 평균 {mean_v:.1f}%"

                fig_m2, stat_m2 = _build_ratio_fig("mktcap_m2", "#0369A1", "시총/M2 (%)", 260 if mobile_view else 300)
                fig_gdp, stat_gdp = _build_ratio_fig("mktcap_gdp", "#0F766E", "시총/GDP (%)", 260 if mobile_view else 300)

                def _draw_ratio_chart(title_txt, stat_txt, fig):
                    st.markdown(
                        f"<div style='font-size:13px; font-weight:700; color:#1B365D; margin:2px 0 4px 0;'>"
                        f"{title_txt} <span style='font-weight:500; font-size:11.5px; color:#64748B;'>({stat_txt})</span></div>",
                        unsafe_allow_html=True,
                    )
                    if fig is not None:
                        st.plotly_chart(fig, use_container_width=True, config=kr_cfg)
                    else:
                        st.info("표시할 시계열 데이터가 없습니다.")

                if mobile_view:
                    _draw_ratio_chart("시가총액 / M2 (%)", stat_m2, fig_m2)
                    st.markdown("<div style='height:6px;'></div>", unsafe_allow_html=True)
                    _draw_ratio_chart("시가총액 / GDP (%)", stat_gdp, fig_gdp)
                else:
                    gc1, gc2 = st.columns(2)
                    with gc1:
                        _draw_ratio_chart("시가총액 / M2 (%) · 유동성 대비 주가", stat_m2, fig_m2)
                    with gc2:
                        _draw_ratio_chart("시가총액 / 명목 GDP (TTM, %) · 버핏지수", stat_gdp, fig_gdp)

                kr_meta = kr_data.get("meta") or {}
                st.caption(
                    f"※ 갱신: {kr_data.get('updated_at', '-')} · "
                    f"시총 {kr_meta.get('mktcap_date', '-')} ({kr_meta.get('mktcap_tril', '-')}조) · "
                    f"M2 {kr_meta.get('m2_ref', '-')} · GDP(TTM) {kr_meta.get('gdp_ref', '-')} · "
                    f"음영: 선택 기간 평균 ±1σ"
                )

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
        total_w = sum(float(w) for _, _, w in WATCHLIST_ETFS if w is not None and float(w) > 0)
        total_w_txt = f"{total_w:.2f}".rstrip("0").rstrip(".")
        if mobile_view:
            st.markdown("<div style='font-size:15px; font-weight:700; color:#0F172A; margin-bottom:4px;'>💼 관심 ETF (퇴직연금)</div>", unsafe_allow_html=True)
            st.caption(f"1M(21일)·6M(126일) 근사 &nbsp;|&nbsp; 표기 합계 **{total_w_txt}%** (막대: 최대 비중 기준)")
        else:
            st.subheader("💼 관심 ETF list (퇴직연금 포트폴리오)")
            st.caption(
                "거래일 기준 근사치: 1 week(5일) · 1 month(21일) · 6 month(126일) · 1 year(252일) &nbsp;|&nbsp; "
                f"**WY 비 합계:** {total_w_txt}% &nbsp;(막대 길이는 최대 비중 ETF 기준 · "
                "🟩 10%↑ &nbsp;🟨 5%↑ &nbsp;🟧 5%미만)"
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
        else:
            chart_hist = fetch_chart_hist_cached(ticker_sym, "max", "1mo").copy()
            slice_bars = {"6mo": 12, "1y": 24, "2y": 36, "5y": 60, "10y": 120}[chart_period]

        if daily_hist.empty or len(daily_hist) < 2 or chart_hist.empty:
            st.warning(f"{selected_name} ({ticker_sym}) 데이터를 불러오지 못했습니다.")
        else:
            last_close = float(daily_hist["Close"].iloc[-1])
            prev_close = float(daily_hist["Close"].iloc[-2])
            day_pct = ((last_close - prev_close) / prev_close) * 100
            day_vol = float(daily_hist["Volume"].iloc[-1])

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
                            f"<td class='rep-date'>{html.escape(str(rp['date']))}</td>"
                            f"<td class='rep-broker'>{html.escape(str(rp['broker']))}</td>"
                            f"<td style='text-align:left; padding-left:6px;'>"
                            f"<a class='rep-link' href='{html.escape(url, quote=True)}' target='_blank' rel='noopener noreferrer' title='{html.escape(full_title, quote=True)}'>{html.escape(title_short)}</a>"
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

    # ==================== [시트 4] 투자 인사이트 ====================
    with tab4:
        sig_items = evaluate_traffic_lights(liq, tnx_val, tnx_diff, usdkrw_val, usdkrw_pct)
        cnt_g = sum(1 for it in sig_items if it["status"] == "green")
        cnt_y = sum(1 for it in sig_items if it["status"] == "yellow")
        cnt_r = sum(1 for it in sig_items if it["status"] == "red")
        cnt_n = sum(1 for it in sig_items if it["status"] == "gray")

        valid_cnt = cnt_g + cnt_y + cnt_r
        if valid_cnt == 0:
            verdict_txt = "데이터 대기 중"
        elif cnt_r >= 3 or (cnt_r >= 2 and cnt_g <= 2):
            verdict_txt = "방어 우선"
        elif cnt_g >= 5 and cnt_r == 0:
            verdict_txt = "적극 확대 검토"
        elif cnt_g >= 4 and cnt_r <= 1:
            verdict_txt = "분할 확대 관찰"
        else:
            verdict_txt = "방어 유지 / 선별 관찰"

        summary_bar_html = (
            "<div class='sig-summary-bar'>"
            f"<span class='sig-pill sig-pill-green'>🟢 우호 {cnt_g}</span>"
            f"<span class='sig-pill sig-pill-yellow'>🟡 중립 {cnt_y}</span>"
            f"<span class='sig-pill sig-pill-red'>🔴 경계 {cnt_r}</span>"
            + (f"<span class='sig-pill sig-pill-gray'>⚪ 대기 {cnt_n}</span>" if cnt_n else "")
            + f"<span class='sig-pill sig-pill-verdict'>종합: {verdict_txt}</span>"
            + "</div>"
        )

        with st.container(border=True, key="group_sig"):
            if mobile_view:
                st.markdown("<div class='pill-badge pill-sig'>🚦 대표 지표 신호등</div>", unsafe_allow_html=True)
                st.markdown(summary_bar_html, unsafe_allow_html=True)
                for row_idx in range(0, len(sig_items), 2):
                    with st.container(key=f"mob_2col_sig_{row_idx // 2 + 1}"):
                        sc1, sc2 = st.columns(2)
                        with sc1:
                            st.markdown(build_sig_card_html(sig_items[row_idx]), unsafe_allow_html=True)
                        with sc2:
                            if row_idx + 1 < len(sig_items):
                                st.markdown(build_sig_card_html(sig_items[row_idx + 1]), unsafe_allow_html=True)
            else:
                sh1, sh2 = st.columns([1.4, 2.2], vertical_alignment="center")
                with sh1:
                    st.markdown("<div class='pill-badge pill-sig' style='margin-bottom:6px;'>🚦 대표 지표 신호등 (매크로 · 유동성 · 추세)</div>", unsafe_allow_html=True)
                with sh2:
                    st.markdown(summary_bar_html, unsafe_allow_html=True)

                for row_idx in (0, 4):
                    cols = st.columns(4)
                    for offset, col in enumerate(cols):
                        with col:
                            st.markdown(build_sig_card_html(sig_items[row_idx + offset]), unsafe_allow_html=True)

        cur_pt = CURRENT_CYCLE_POINT.lower() if CURRENT_CYCLE_POINT.lower() in CYCLE_STAGE_INFO else "e"
        cycle_opts = list("abcdefgh")
        cycle_labels = {
            k: (f"{k} · {CYCLE_STAGE_INFO[k]['short']} ★ 현재 판단" if k == cur_pt else f"{k} · {CYCLE_STAGE_INFO[k]['short']}")
            for k in cycle_opts
        }
        foc_idx = cycle_opts.index(st.session_state["state_cycle_focus"])

        def _render_cycle_detail(pt_key):
            info_c = CYCLE_STAGE_INFO[pt_key]
            now_badge = "<span class='cycle-now-tag'>WY 현재 판단 위치</span>" if pt_key == cur_pt else ""
            quote_html = f"<div class='cycle-quote'>{info_c['quote']}</div>" if info_c["quote"] else ""
            st.markdown(
                f"<div class='cycle-detail-card' style='border-left-color:{info_c['color']};'>"
                f"<div class='cycle-detail-head'>"
                f"<span class='cycle-pt-chip' style='background-color:{info_c['color']};'>{pt_key.upper()}</span>"
                f"<span class='cycle-detail-title'>{info_c['phase']}</span>"
                f"{now_badge}"
                f"</div>"
                f"<div class='cycle-detail-row'><span class='cycle-detail-label'>구간 특징:</span> {info_c['summary']}</div>"
                f"<div class='cycle-detail-row'><span class='cycle-detail-label'>시장 심리:</span> {info_c['psychology']}</div>"
                f"<div class='cycle-detail-row'><span class='cycle-detail-label'>대응 원칙:</span> {info_c['guide']}</div>"
                f"{quote_html}"
                f"</div>",
                unsafe_allow_html=True,
            )

        with st.container(border=True, key="group_cycle"):
            st.markdown(
                f"<div class='pill-badge pill-cyc'>📈 하워드 막스 마켓 사이클 (현재 판단: {cur_pt} · {CYCLE_UPDATED_DATE})</div>",
                unsafe_allow_html=True,
            )
            st.caption("『투자와 마켓 사이클의 법칙』 기반 8단계(a~h) · 현재 판단 위치는 코드 상단 `CURRENT_CYCLE_POINT`에서 변경할 수 있습니다.")

            if mobile_view:
                focus_pt = st.selectbox(
                    "해설 볼 단계",
                    cycle_opts,
                    index=foc_idx,
                    format_func=lambda k: cycle_labels[k],
                    label_visibility="collapsed",
                    key="tab4_cycle_sel_mob",
                    on_change=_sync_state,
                    args=("tab4_cycle_sel_mob", "state_cycle_focus"),
                )
                fig_cyc = build_cycle_figure(current_pt=cur_pt, focus_pt=focus_pt, mobile_view=True)
                st.plotly_chart(fig_cyc, use_container_width=True, config={"displayModeBar": False})
                _render_cycle_detail(focus_pt)
            else:
                cy_l, cy_r = st.columns([1.42, 1.0], vertical_alignment="top")
                with cy_r:
                    focus_pt = st.selectbox(
                        "단계별 특징 살펴보기",
                        cycle_opts,
                        index=foc_idx,
                        format_func=lambda k: cycle_labels[k],
                        key="tab4_cycle_sel_pc",
                        on_change=_sync_state,
                        args=("tab4_cycle_sel_pc", "state_cycle_focus"),
                    )
                    _render_cycle_detail(focus_pt)
                with cy_l:
                    fig_cyc = build_cycle_figure(current_pt=cur_pt, focus_pt=focus_pt, mobile_view=False)
                    st.plotly_chart(fig_cyc, use_container_width=True)

            with st.expander("🖼️ 『투자와 마켓 사이클의 법칙』 한 장 요약 이미지 보기", expanded=False):
                if os.path.exists(CYCLE_IMAGE_PATH):
                    st.image(CYCLE_IMAGE_PATH, use_container_width=True)
                else:
                    st.info(
                        f"요약 이미지를 GitHub 저장소의 **`{CYCLE_IMAGE_PATH}`** 경로에 업로드해 두시면 "
                        "이곳에서 바로 펼쳐보실 수 있습니다."
                    )

        with st.container(border=True, key="group_memo"):
            st.markdown(
                f"<div class='pill-badge pill-memo'>📝 WY 개인 생각 & 전략 메모 (updated on {CYCLE_UPDATED_DATE})</div>",
                unsafe_allow_html=True,
            )
            if mobile_view:
                for mc in WY_MEMO_CARDS:
                    st.markdown(
                        f"<div class='memo-card' style='border-left-color:{mc['accent']};'>"
                        f"<div class='memo-card-title'>{mc['icon']} {mc['title']}</div>"
                        f"<div class='memo-card-body'>{mc['body']}</div>"
                        f"</div>",
                        unsafe_allow_html=True,
                    )
            else:
                m_cols = st.columns(3)
                for col, mc in zip(m_cols, WY_MEMO_CARDS):
                    with col:
                        st.markdown(
                            f"<div class='memo-card' style='border-left-color:{mc['accent']};'>"
                            f"<div class='memo-card-title'>{mc['icon']} {mc['title']}</div>"
                            f"<div class='memo-card-body'>{mc['body']}</div>"
                            f"</div>",
                            unsafe_allow_html=True,
                        )

            with st.expander("📅 이전 메모 기록 (투자 일지)", expanded=False):
                for dt_str, cyc_str, text_str in WY_MEMO_HISTORY:
                    st.markdown(
                        f"<div class='memo-hist-item'>"
                        f"<div class='memo-hist-meta'>{dt_str} · 사이클 판단: {cyc_str}</div>"
                        f"{text_str}"
                        f"</div>",
                        unsafe_allow_html=True,
                    )

    # ==================== [시트 5] 주요 일정 + OpenDART 자동 공시 피드 ====================
    with tab5:
        all_events = parse_schedule_events(SCHEDULE_EVENTS, today_kst)
        filter_opts = ["전체", "중요지표", "금리결정", "기업 IR", "배당"]
        short_to_key = {v["short"]: k for k, v in SCHEDULE_SECTIONS.items()}
        f_idx = filter_opts.index(st.session_state["state_sched_filter"])

        with st.container(border=True, key="group_sched"):
            if mobile_view:
                st.markdown(
                    f"<div class='pill-badge pill-sched'>📅 주요 일정 ({SCHEDULE_UPDATED_DATE})</div>",
                    unsafe_allow_html=True,
                )
                with st.container(key="mob_row_sched_ctrl"):
                    sc_l, sc_r = st.columns([1.25, 1.0], vertical_alignment="center")
                    with sc_l:
                        picked_filter = st.selectbox(
                            "섹션 필터",
                            filter_opts,
                            index=f_idx,
                            label_visibility="collapsed",
                            key="tab5_sched_filter_mob",
                            on_change=_sync_state,
                            args=("tab5_sched_filter_mob", "state_sched_filter"),
                        )
                    with sc_r:
                        only_upcoming = st.toggle(
                            "예정만",
                            value=st.session_state["state_sched_upcoming"],
                            key="tab5_sched_upcoming_mob",
                            on_change=_sync_state,
                            args=("tab5_sched_upcoming_mob", "state_sched_upcoming"),
                        )
            else:
                sh_l, sh_r = st.columns([2.2, 2.8], vertical_alignment="center")
                with sh_l:
                    st.markdown(
                        f"<div class='pill-badge pill-sched' style='margin-bottom:4px;'>"
                        f"📅 주요 일정 (지표 · 금리 · 기업 IR · 배당 · {SCHEDULE_UPDATED_DATE})</div>",
                        unsafe_allow_html=True,
                    )
                with sh_r:
                    fc_l, fc_r = st.columns([2.7, 1.2], vertical_alignment="center")
                    with fc_l:
                        picked_filter = st.radio(
                            "섹션 필터",
                            filter_opts,
                            index=f_idx,
                            horizontal=True,
                            label_visibility="collapsed",
                            key="tab5_sched_filter_pc",
                            on_change=_sync_state,
                            args=("tab5_sched_filter_pc", "state_sched_filter"),
                        )
                    with fc_r:
                        only_upcoming = st.toggle(
                            "다가오는 일정만",
                            value=st.session_state["state_sched_upcoming"],
                            key="tab5_sched_upcoming_pc",
                            on_change=_sync_state,
                            args=("tab5_sched_upcoming_pc", "state_sched_upcoming"),
                        )

            base_events = [e for e in all_events if e["d_days"] >= 0] if only_upcoming else all_events
            sec_counts = {k: sum(1 for e in base_events if e["section"] == k) for k in SCHEDULE_SECTIONS}

            legend_pills = [
                f"<span class='sched-legend-pill' style='background-color:{meta['bg']}; color:{meta['color']}; border-color:{meta['border']};'>"
                f"{meta['icon']} {meta['short']} {sec_counts[k]}</span>"
                for k, meta in SCHEDULE_SECTIONS.items()
            ]
            upcoming_all = [e for e in all_events if e["d_days"] >= 0]
            if upcoming_all:
                nxt = upcoming_all[0]
                nxt_dday = "D-Day" if nxt["d_days"] == 0 else f"D-{nxt['d_days']}"
                nxt_md = nxt["date_obj"].strftime("%m.%d")
                legend_pills.append(
                    f"<span class='sched-legend-pill' style='background-color:#1B365D; color:#FFFFFF;'>"
                    f"다음: {nxt_dday} ({nxt_md} {SCHEDULE_SECTIONS[nxt['section']]['short']})</span>"
                )
            st.markdown(f"<div class='sched-summary-bar'>{''.join(legend_pills)}</div>", unsafe_allow_html=True)
            st.caption("※ **`예시`** 배지 항목은 화면 구성용 기본 일정입니다. 아래 자동 공시 피드에서 실제 날짜를 확인한 뒤 `SCHEDULE_EVENTS`를 수정하고 `\"확정\"`으로 변경해 주세요.")

            if picked_filter == "전체":
                shown_events = base_events
            else:
                target_sec = short_to_key[picked_filter]
                shown_events = [e for e in base_events if e["section"] == target_sec]

            if not shown_events:
                st.info("선택한 조건에 해당하는 일정이 없습니다. `다가오는 일정만` 토글을 끄거나 필터를 `전체`로 바꿔 보세요.")
            else:
                grouped = {}
                for ev in shown_events:
                    ym_key = (ev["date_obj"].year, ev["date_obj"].month)
                    grouped.setdefault(ym_key, []).append(ev)

                for (yr, mo), ev_list in sorted(grouped.items()):
                    st.markdown(
                        f"<div class='sched-month-hdr'>"
                        f"<span>{yr}년 {mo}월</span>"
                        f"<span class='sched-month-cnt'>{len(ev_list)}건</span>"
                        f"</div>",
                        unsafe_allow_html=True,
                    )
                    if mobile_view:
                        for ev in ev_list:
                            st.markdown(build_sched_card_html(ev), unsafe_allow_html=True)
                    else:
                        for idx in range(0, len(ev_list), 2):
                            sc1, sc2 = st.columns(2)
                            with sc1:
                                st.markdown(build_sched_card_html(ev_list[idx]), unsafe_allow_html=True)
                            with sc2:
                                if idx + 1 < len(ev_list):
                                    st.markdown(build_sched_card_html(ev_list[idx + 1]), unsafe_allow_html=True)

            with st.expander("📋 일정 업데이트 가이드 · IR 체크 대상 기업", expanded=False):
                watch_str = ", ".join(f"{name}({sym.replace('.KS', '').replace('.KQ', '')})" for name, sym in WATCHLIST_STOCKS.items())
                st.markdown(
                    f"**1) 관심종목 IR 체크 대상 ({len(WATCHLIST_STOCKS)}종):** {watch_str}  \n"
                    f"**2) 추가 점검 대상:** 코스피 · 코스닥 시가총액 Top 10 기업 IR/실적 발표, 연준 FOMC · 한은 금통위 · 미국 CPI/PCE/고용보고서  \n"
                    f"**3) 반복 분배 일정 참고:** `TIGER 미국달러단기채권액티브(329750)` 연 1회(매년 11월 마지막 영업일 기준, 통상 12월 초 지급)  \n"
                    f"**4) 수정 위치:** `app.py` 상단 `SCHEDULE_EVENTS` 리스트에 딕셔너리 한 줄을 추가/수정하고 `status`를 `\"확정\"`, `\"예상\"`, `\"예시\"` 중 하나로 입력하시면 됩니다. (`url`에 링크를 넣으면 카드 하단에 바로가기 버튼이 자동으로 표시됩니다.)"
                )

        # --- 하단: OpenDART 자동 공시 피드 ---
                # --- 하단: OpenDART 자동 공시 피드 (GitHub Actions JSON 기반) ---
        dart_feed_path = "assets/dart_feed.json"
        with st.container(border=True, key="group_dart"):
            st.markdown(
                "<div class='pill-badge pill-dart'>📡 자동 공시 피드 (OpenDART · IR · 실적 · 배당)</div>",
                unsafe_allow_html=True,
            )

            if not os.path.exists(dart_feed_path):
                st.info(
                    "**자동 공시 데이터(`assets/dart_feed.json`)가 아직 생성되지 않았습니다.**  \n"
                    "GitHub **`Settings → Secrets → Actions`**에 `OPENDART_API_KEY` 등록 후 "
                    "**`Actions → Update OpenDART Feed → Run workflow`**를 한 번 실행해 주세요."
                )
            else:
                dart_bundle = load_dart_feed_bundle(dart_feed_path)
                if dart_bundle["corp_err"]:
                    st.warning(f"OpenDART 고유번호 목록 조회 실패: {dart_bundle['corp_err']}")
                else:
                    if dart_bundle["top_notes"]:
                        st.caption(f"※ {', '.join(dart_bundle['top_notes'])} — 관심종목 기준으로만 조회합니다.")
                    if dart_bundle["errors"]:
                        err_sample = ", ".join(dart_bundle["errors"][:3])
                        more = f" 외 {len(dart_bundle['errors']) - 3}건" if len(dart_bundle["errors"]) > 3 else ""
                        st.warning(f"일부 기업 공시 조회 오류: {err_sample}{more}")

                    cat_opts = ["전체", "IR·실적", "배당·환원"]
                    grp_opts = ["전체", "관심종목", "코스피 Top10", "코스닥 Top10"]
                    day_opts = ["30일", "60일", "90일"]

                    c_idx = cat_opts.index(st.session_state["state_dart_cat"])
                    g_idx = grp_opts.index(st.session_state["state_dart_grp"])
                    d_idx = day_opts.index(st.session_state["state_dart_days"])

                    if mobile_view:
                        with st.container(key="mob_2col_dart_c1"):
                            dc1, dc2 = st.columns(2)
                            with dc1:
                                dart_cat = st.selectbox(
                                    "분류", cat_opts, index=c_idx, label_visibility="collapsed",
                                    key="tab5_dart_cat_mob", on_change=_sync_state,
                                    args=("tab5_dart_cat_mob", "state_dart_cat"),
                                )
                            with dc2:
                                dart_days = st.selectbox(
                                    "기간", day_opts, index=d_idx, label_visibility="collapsed",
                                    key="tab5_dart_days_mob", on_change=_sync_state,
                                    args=("tab5_dart_days_mob", "state_dart_days"),
                                )
                        dart_grp = st.selectbox(
                            "그룹", grp_opts, index=g_idx, label_visibility="collapsed",
                            key="tab5_dart_grp_mob", on_change=_sync_state,
                            args=("tab5_dart_grp_mob", "state_dart_grp"),
                        )
                    else:
                        dc1, dc2, dc3 = st.columns([1.6, 2.2, 1.0], vertical_alignment="center")
                        with dc1:
                            dart_cat = st.radio(
                                "분류", cat_opts, index=c_idx, horizontal=True, label_visibility="collapsed",
                                key="tab5_dart_cat_pc", on_change=_sync_state,
                                args=("tab5_dart_cat_pc", "state_dart_cat"),
                            )
                        with dc2:
                            dart_grp = st.radio(
                                "그룹", grp_opts, index=g_idx, horizontal=True, label_visibility="collapsed",
                                key="tab5_dart_grp_pc", on_change=_sync_state,
                                args=("tab5_dart_grp_pc", "state_dart_grp"),
                            )
                        with dc3:
                            dart_days = st.selectbox(
                                "기간", day_opts, index=d_idx, label_visibility="collapsed",
                                key="tab5_dart_days_pc", on_change=_sync_state,
                                args=("tab5_dart_days_pc", "state_dart_days"),
                            )

                    days_num = {"30일": 30, "60일": 60, "90일": 90}[dart_days]
                    min_dt_str = (today_kst - timedelta(days=days_num)).strftime("%Y%m%d")

                    filtered = [r for r in dart_bundle["rows"] if r["rcept_dt"] >= min_dt_str]
                    if dart_cat == "IR·실적":
                        filtered = [r for r in filtered if r["cat"] == "ir"]
                    elif dart_cat == "배당·환원":
                        filtered = [r for r in filtered if r["cat"] == "dividend"]
                    if dart_grp != "전체":
                        filtered = [r for r in filtered if dart_grp in r["groups"]]

                    st.caption(
                        f"모니터링 기업 **{len(dart_bundle['targets'])}개사** · 최근 {dart_days} 조건 일치 **{len(filtered)}건** "
                        f"(공시 1시간 캐시 · 제목 클릭 시 DART 원문 이동)"
                    )

                    if not filtered:
                        st.info("선택한 기간·분류 조건에 해당하는 IR·실적·배당 공시가 없습니다. 조회 기간을 `90일`로 넓혀 확인해 보세요.")
                    else:
                        st.markdown(build_dart_feed_html(filtered[:40], mobile_view=mobile_view), unsafe_allow_html=True)
                        if len(filtered) > 40:
                            st.caption(f"※ 최신 40건만 표시 중입니다 (전체 {len(filtered)}건).")

                    with st.expander(f"🔎 현재 모니터링 중인 기업 목록 ({len(dart_bundle['targets'])}개사)", expanded=False):
                        grp_view = {"관심종목": [], "코스피 Top10": [], "코스닥 Top10": []}
                        for _, nm, grps in dart_bundle["targets"]:
                            for g in grps:
                                if g in grp_view:
                                    grp_view[g].append(nm)
                        for g_label, names in grp_view.items():
                            st.markdown(f"**{g_label} ({len(names)}):** " + (", ".join(names) if names else "-"))

show_dashboard(mobile_view=is_mobile)







































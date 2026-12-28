import streamlit as st
import yfinance as yf
import pandas as pd
import requests
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime
from zoneinfo import ZoneInfo

st.set_page_config(page_title="Investment Dashboard (created by WY)", layout="wide")

# 시안 C + 안 2(언더라인 리포트형, 3개 탭 동일 너비) + 커스텀 ETF 테이블 & 코멘트 박스 & 재무제표 CSS
st.markdown(
    """
    <style>
    /* 안 2: 언더라인 리포트형 상단 탭 디자인 (3개 탭 동일 가로 크기 + 중앙 정렬) */
    div[data-testid="stTabs"] [data-baseweb="tab-list"] {
        display: flex !important;
        width: 100% !important;
        gap: 16px !important;
        background-color: transparent !important;
        border-bottom: 1.5px solid #CBD5E1 !important;
        padding: 0px !important;
        margin-bottom: 22px !important;
    }
    div[data-testid="stTabs"] [data-baseweb="tab"] {
        flex: 1 1 0px !important;
        justify-content: center !important;
        height: 48px !important;
        padding: 0px 12px 10px 12px !important;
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
    /* 기존 Streamlit 기본 빨간색 하이라이트 선 완전 제거 */
    div[data-testid="stTabs"] [data-baseweb="tab-highlight"],
    div[data-testid="stTabs"] [data-baseweb="tab-border"],
    [data-baseweb="tab-highlight"] {
        display: none !important;
        height: 0px !important;
        background-color: transparent !important;
    }

    /* 큰 그룹 프레임 (국내/미국/코인·금) */
    div[class*="st-key-group_kr"],
    div[class*="st-key-group_us"],
    div[class*="st-key-group_alt"] {
        border: 1.5px solid #CBD5E1 !important;
        border-radius: 16px !important;
        padding: 18px 20px 14px 20px !important;
        background-color: #F8FAFC !important;
        margin-bottom: 18px !important;
    }
    div[class*="st-key-kr_box"],
    div[class*="st-key-us_box"],
    div[class*="st-key-alt_box"],
    div[class*="st-key-stk_metric"] {
        border: 1px solid #E2E8F0 !important;
        border-radius: 12px !important;
        background-color: #FFFFFF !important;
        box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04) !important;
        transition: transform 0.15s ease, box-shadow 0.15s ease;
    }
    div[class*="st-key-kr_box"]:hover,
    div[class*="st-key-us_box"]:hover,
    div[class*="st-key-alt_box"]:hover {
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

    /* 강화된 커스텀 ETF / 재무제표 테이블 스타일 */
    .etf-table-wrap {
        width: 100%;
        overflow-x: auto;
        border-radius: 14px;
        border: 1px solid #CBD5E1;
        box-shadow: 0 4px 14px rgba(15, 23, 42, 0.05);
        background-color: #FFFFFF;
        margin-top: 8px;
    }
    table.etf-table {
        width: 100%;
        border-collapse: collapse;
        font-size: 14px;
        font-variant-numeric: tabular-nums;
    }
    table.etf-table thead th {
        background-color: #1B365D;
        color: #FFFFFF;
        font-weight: 600;
        padding: 13px 12px;
        text-align: center;
        border-bottom: 2px solid #0F172A;
        white-space: nowrap;
        letter-spacing: -0.2px;
    }
    table.etf-table thead th:first-child {
        text-align: left;
        padding-left: 18px;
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
        padding: 12px 12px;
        text-align: center;
        vertical-align: middle;
        white-space: nowrap;
        color: #1E293B;
    }
    table.etf-table tbody td.col-name {
        text-align: left;
        padding-left: 18px;
        font-weight: 600;
        color: #0F172A;
    }
    table.etf-table tbody td.col-code {
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Noto Sans KR", sans-serif;
        font-size: 13px;
        font-weight: 500;
        color: #475569;
        letter-spacing: 0.2px;
    }
    table.etf-table tbody td.col-price {
        text-align: right;
        padding-right: 16px;
        font-weight: 600;
        color: #0F172A;
    }
    .ret-badge {
        display: inline-block;
        min-width: 68px;
        padding: 3px 8px;
        border-radius: 6px;
        font-weight: 600;
        font-size: 13px;
    }
    .ret-up { background-color: #FEF2F2; color: #DC2626; }
    .ret-down { background-color: #EFF6FF; color: #2563EB; }
    .ret-flat { background-color: #F1F5F9; color: #475569; }
    .ret-na { color: #94A3B8; font-weight: 400; }

    .hold-dot {
        display: inline-block;
        width: 24px;
        height: 24px;
        border-radius: 6px;
        vertical-align: middle;
    }
    .hold-high { background-color: #16A34A; }   /* 10% 이상: 녹색 */
    .hold-mid  { background-color: #FACC15; }   /* 5% 이상: 노랑 */
    .hold-low  { background-color: #FB923C; }   /* 5% 미만: 주황 */

    /* 섹션 서브 카드 (애널리스트 컨센서스, 재무제표) */
    .sub-card {
        background-color: #FFFFFF;
        border: 1px solid #CBD5E1;
        border-radius: 14px;
        padding: 18px 20px;
        box-shadow: 0 2px 10px rgba(15, 23, 42, 0.04);
        margin-top: 8px;
    }
    .sub-card-title {
        font-size: 15px;
        font-weight: 700;
        color: #1B365D;
        margin-bottom: 12px;
        display: flex;
        align-items: center;
        gap: 6px;
    }
    .target-bar-bg {
        position: relative;
        height: 12px;
        background: linear-gradient(90deg, #93C5FD 0%, #CBD5E1 50%, #FCA5A5 100%);
        border-radius: 999px;
        margin: 18px 0 8px 0;
    }
    .target-marker {
        position: absolute;
        top: -5px;
        width: 4px;
        height: 22px;
        border-radius: 2px;
        transform: translateX(-50%);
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

# ==================== [탭 3] 관심종목 (개인투자) 예시 목록 ====================
# 추후 원하시는 종목으로 자유롭게 교체하실 수 있습니다.
WATCHLIST_STOCKS = {
    "삼성전자 (005930)": "005930.KS",
    "SK하이닉스 (000660)": "000660.KS",
    "현대차 (005380)": "005380.KS",
    "POSCO홀딩스 (005490)": "005490.KS",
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

# 제목
st.markdown(
    "<h1 style='margin-bottom: 0.2rem;'>📈 Investment Dashboard "
    "<span style='font-size: 0.45em; font-weight: 400; color: #64748B;'>(created by WY)</span></h1>",
    unsafe_allow_html=True,
)
st.write("상단 3개 탭을 눌러 화면을 전환할 수 있습니다. 데이터는 **1분마다 자동으로** 업데이트됩니다.")

# ==================== 공용 유틸 함수 ====================
def colorize_supply(val_str):
    text = f"{val_str}억" if val_str not in ("-", "로딩 실패") else val_str
    if val_str.startswith("+"):
        return f"<span style='color:#0055FF; font-weight:600;'>{text}</span>"
    elif val_str.startswith("-"):
        return f"<span style='color:#E53935; font-weight:600;'>{text}</span>"
    return f"<span style='color:#666666;'>{text}</span>"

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

def get_kr_10y_bond():
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    errors = []
    try:
        fred_url = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=IRLTLT01KRM156N"
        res = requests.get(fred_url, headers=headers, timeout=7)
        if res.status_code == 200 and "," in res.text:
            lines = [
                line.strip()
                for line in res.text.strip().split("\n")
                if line.strip() and "," in line and not line.endswith(".")
            ]
            data_lines = [l for l in lines if l[0].isdigit()]
            if len(data_lines) >= 2:
                last_date, last_val = data_lines[-1].split(",")
                prev_date, prev_val = data_lines[-2].split(",")
                val = float(last_val)
                diff = val - float(prev_val)
                return "한국 10년물 국채금리 (%)", f"{val:,.2f}%", f"{diff:+.2f}%p", f"FRED ({last_date[:7]})"
            else:
                errors.append(f"FRED 데이터부족({len(data_lines)})")
        else:
            errors.append(f"FRED HTTP {res.status_code}")
    except Exception as e:
        errors.append(f"FRED 에러: {str(e)[:20]}")

    for etf_code, etf_name in [
        ("148070.KS", "국고채10년 ETF (148070)"),
        ("152380.KS", "국고채선물10년 ETF (152380)"),
    ]:
        try:
            ticker = yf.Ticker(etf_code)
            hist = ticker.history(period="5d")
            if len(hist) >= 2:
                last = hist["Close"].iloc[-1]
                prev = hist["Close"].iloc[-2]
                pct = ((last - prev) / prev) * 100
                return etf_name, f"{last:,.0f}원", f"{pct:+.2f}%", "금리 대신 ETF (Yahoo Finance)"
        except Exception as e:
            errors.append(f"{etf_code}:{str(e)[:15]}")

    err_summary = " / ".join(errors)[:45]
    return "한국 10년물 국채금리 (%)", "데이터 없음", None, f"원인: {err_summary}"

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

def build_etf_html_table(item_list):
    rows_html = []
    for name, symbol, weight in item_list:
        clean_code = symbol.replace(".KS", "").replace(".KQ", "")
        price_str = "조회 불가"
        r1d = r1w = r1m = r6m = r1y = None
        is_kr = symbol.endswith((".KS", ".KQ"))
        try:
            hist = yf.Ticker(symbol).history(period="14mo")["Close"].dropna()
            if len(hist) >= 2:
                last = hist.iloc[-1]
                price_str = f"{last:,.0f}원" if is_kr else f"${last:,.2f}"

                def calc_ret(days_back):
                    if len(hist) > days_back:
                        prev = hist.iloc[-(days_back + 1)]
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

        row = (
            f"<tr>"
            f"<td class='col-name'>{name}</td>"
            f"<td class='col-code'>{clean_code}</td>"
            f"<td class='col-price'>{price_str}</td>"
            f"<td>{fmt_ret_badge(r1d)}</td>"
            f"<td>{fmt_ret_badge(r1w)}</td>"
            f"<td>{fmt_ret_badge(r1m)}</td>"
            f"<td>{fmt_ret_badge(r6m)}</td>"
            f"<td>{fmt_ret_badge(r1y)}</td>"
            f"<td>{fmt_hold_cell(weight)}</td>"
            f"</tr>"
        )
        rows_html.append(row)

    html = (
        "<div class='etf-table-wrap'>"
        "<table class='etf-table'>"
        "<thead><tr>"
        "<th>종목명</th>"
        "<th>코드</th>"
        "<th>현재가</th>"
        "<th>등락(전일)</th>"
        "<th>1주일</th>"
        "<th>1달</th>"
        "<th>6달</th>"
        "<th>1년</th>"
        "<th>WY 보유</th>"
        "</tr></thead>"
        f"<tbody>{''.join(rows_html)}</tbody>"
        "</table></div>"
    )
    return html

# 금액(시가총액, 재무제표)을 한국/미국 단위로 읽기 쉽게 변환하는 함수
def fmt_large_num(val, is_kr=True):
    if val is None or pd.isna(val):
        return "-"
    try:
        v = float(val)
        if is_kr:
            if abs(v) >= 1e12:
                return f"{v / 1e12:,.2f}조원"
            elif abs(v) >= 1e8:
                return f"{v / 1e8:,.0f}억원"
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

# ==================== 메인 대시보드 ====================
@st.fragment(run_every="1m")
def show_dashboard():
    now_kst = datetime.now(ZoneInfo("Asia/Seoul")).strftime("%Y-%m-%d %H:%M:%S")
    col_time, col_btn = st.columns([4, 1])
    with col_time:
        st.caption(f"🕒 마지막 업데이트: {now_kst} (KST)")
    with col_btn:
        if st.button("🔄 지금 새로고침"):
            st.rerun(scope="fragment")

    tab1, tab2, tab3 = st.tabs(["📊 주요 시장 지표", "⭐ 관심 ETF (퇴직연금)", "📌 관심종목 (개인투자)"])

    # ==================== [시트 1] 주요 시장 지표 ====================
    with tab1:
        def fetch_price(symbol):
            ticker = yf.Ticker(symbol)
            hist = ticker.history(period="5d")
            if len(hist) >= 2:
                last = hist["Close"].iloc[-1]
                prev = getattr(ticker.fast_info, "previous_close", None)
                if prev is None or prev == 0 or prev == last:
                    prev = hist["Close"].iloc[-2]
                diff = last - prev
                pct = (diff / prev) * 100
                return last, diff, pct
            return None, None, None

        kospi_val, kospi_diff, kospi_pct = fetch_price("^KS11")
        kosdaq_val, kosdaq_diff, kosdaq_pct = fetch_price("^KQ11")
        usdkrw_val, usdkrw_diff, usdkrw_pct = fetch_price("KRW=X")
        kr10y_title, kr10y_val_str, kr10y_delta_str, kr10y_src = get_kr_10y_bond()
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

        with st.container(border=True, key="group_kr"):
            st.markdown("<div class='pill-badge pill-kr'>🇰🇷 국내시장 (Korea Market & FX)</div>", unsafe_allow_html=True)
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

    # ==================== [시트 2] 관심 ETF (퇴직연금) ====================
    with tab2:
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
            "거래일 기준 근사치: 1주일(5일) · 1달(21일) · 6달(126일) · 1년(252일) &nbsp;|&nbsp; "
            "**WY 보유 기준:** "
            "🟩 10% 이상 &nbsp;&nbsp;"
            "🟨 5% 이상 &nbsp;&nbsp;"
            "🟧 5% 미만 &nbsp;&nbsp;"
            "⬜ 미보유(공란)"
        )
        table_html = build_etf_html_table(WATCHLIST_ETFS)
        st.markdown(table_html, unsafe_allow_html=True)

    # ==================== [시트 3] 관심종목 (개인투자) - 삼성전자 예시 ====================
    with tab3:
        st.subheader("📌 관심종목 상세 분석 (개인투자)")

        sel_col1, sel_col2 = st.columns([2, 1])
        with sel_col1:
            selected_label = st.selectbox(
                "분석할 종목 선택 (기본: 삼성전자)",
                list(WATCHLIST_STOCKS.keys()),
                index=0,
                key="tab3_stock_select",
            )
        with sel_col2:
            chart_period = st.selectbox(
                "차트 조회 기간",
                ["6mo", "1y", "2y", "5y"],
                index=1,
                key="tab3_chart_period",
            )

        ticker_sym = WATCHLIST_STOCKS[selected_label]
        is_kr_stock = ticker_sym.endswith((".KS", ".KQ"))
        tk = yf.Ticker(ticker_sym)

        try:
            info = tk.info or {}
        except Exception:
            info = {}

        # 이동평균선 120일선 계산을 위해 충분한 기간 데이터 불러오기
        fetch_per = "1y" if chart_period == "6mo" else chart_period
        hist = tk.history(period=fetch_per)

        if hist.empty or len(hist) < 2:
            st.warning(f"{selected_label} ({ticker_sym}) 데이터를 불러오지 못했습니다.")
        else:
            last_close = hist["Close"].iloc[-1]
            prev_close = hist["Close"].iloc[-2]
            day_pct = ((last_close - prev_close) / prev_close) * 100
            day_open = hist["Open"].iloc[-1]
            day_vol = hist["Volume"].iloc[-1]

            market_cap = info.get("marketCap")
            per = info.get("trailingPE") or info.get("forwardPE")
            pbr = info.get("priceToBook")

            price_fmt = f"{last_close:,.0f}원" if is_kr_stock else f"${last_close:,.2f}"
            open_fmt = f"{day_open:,.0f}원" if is_kr_stock else f"${day_open:,.2f}"

            # 1) 핵심 지표 5개 카드 (현재가, 시가총액, PER, PBR, 시가/거래량)
            m1, m2, m3, m4, m5 = st.columns(5)
            with m1:
                with st.container(border=True, height=120, key="stk_metric1"):
                    st.metric("현재가", price_fmt, f"{day_pct:+.2f}%")
            with m2:
                with st.container(border=True, height=120, key="stk_metric2"):
                    st.metric("시가총액", fmt_large_num(market_cap, is_kr_stock))
            with m3:
                with st.container(border=True, height=120, key="stk_metric3"):
                    st.metric("PER", f"{per:,.2f}배" if per else "-")
            with m4:
                with st.container(border=True, height=120, key="stk_metric4"):
                    st.metric("PBR", f"{pbr:,.2f}배" if pbr else "-")
            with m5:
                with st.container(border=True, height=120, key="stk_metric5"):
                    st.metric("시가 / 거래량", open_fmt, f"{day_vol:,.0f}주")

            # 2) 인터랙티브 캔들 차트 + 고정 이동평균선 (5, 10, 20, 40, 60, 120일선) + 거래량
            ma_config = [
                (5, "#EF4444", "5일선"),
                (10, "#F97316", "10일선"),
                (20, "#EAB308", "20일선"),
                (40, "#22C55E", "40일선"),
                (60, "#3B82F6", "60일선"),
                (120, "#8B5CF6", "120일선"),
            ]
            for window, _, col_name in ma_config:
                hist[col_name] = hist["Close"].rolling(window=window).mean()

            # 6mo 선택 시 120일선은 1y 데이터로 계산 후 최근 126거래일만 자름
            plot_df = hist.tail(126) if chart_period == "6mo" else hist

            fig = make_subplots(
                rows=2,
                cols=1,
                shared_xaxes=True,
                vertical_spacing=0.05,
                row_heights=[0.74, 0.26],
            )

            # 캔들스틱 (한국식: 양봉 빨강, 음봉 파랑)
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
                row=1,
                col=1,
            )

            # 고정 이동평균선 6개 (5, 10, 20, 40, 60, 120일선)
            for _, color, col_name in ma_config:
                fig.add_trace(
                    go.Scatter(
                        x=plot_df.index,
                        y=plot_df[col_name],
                        mode="lines",
                        name=col_name,
                        line=dict(color=color, width=1.6),
                    ),
                    row=1,
                    col=1,
                )

            # 거래량 막대 (양봉 빨강, 음봉 파랑)
            vol_colors = [
                "#DC2626" if c >= o else "#2563EB"
                for c, o in zip(plot_df["Close"], plot_df["Open"])
            ]
            fig.add_trace(
                go.Bar(
                    x=plot_df.index,
                    y=plot_df["Volume"],
                    name="거래량",
                    marker_color=vol_colors,
                    opacity=0.65,
                ),
                row=2,
                col=1,
            )

            fig.update_layout(
                title=dict(
                    text=f"{selected_label} 일봉 차트 (5 · 10 · 20 · 40 · 60 · 120일선)",
                    font=dict(size=16, color="#1B365D"),
                ),
                height=560,
                template="plotly_white",
                xaxis_rangeslider_visible=False,
                hovermode="x unified",
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
                margin=dict(l=20, r=20, t=55, b=20),
            )
            fig.update_yaxes(title_text="가격", row=1, col=1)
            fig.update_yaxes(title_text="거래량", row=2, col=1)

            st.plotly_chart(fig, use_container_width=True)

            # 3) 하단 2단 구성: 좌측 [애널리스트 목표가격 종합] / 우측 [메인 재무제표]
            bot_left, bot_right = st.columns([1, 1.35])

            with bot_left:
                target_mean = info.get("targetMeanPrice")
                target_high = info.get("targetHighPrice")
                target_low = info.get("targetLowPrice")
                analyst_cnt = info.get("numberOfAnalystOpinions")
                rec_key = str(info.get("recommendationKey", "-")).upper().replace("_", " ")

                st.markdown("<div class='sub-card'><div class='sub-card-title'>🎯 애널리스트 목표가격 종합 (Consensus)</div>", unsafe_allow_html=True)
                if target_mean and target_low and target_high:
                    upside = ((target_mean - last_close) / last_close) * 100
                    t_mean_str = f"{target_mean:,.0f}원" if is_kr_stock else f"${target_mean:,.2f}"
                    t_high_str = f"{target_high:,.0f}원" if is_kr_stock else f"${target_high:,.2f}"
                    t_low_str = f"{target_low:,.0f}원" if is_kr_stock else f"${target_low:,.2f}"

                    c_t1, c_t2, c_t3 = st.columns(3)
                    c_t1.metric("평균 목표가", t_mean_str, f"{upside:+.1f}% 여력")
                    c_t2.metric("최고 목표가", t_high_str)
                    c_t3.metric("최저 목표가", t_low_str)

                    # 게이지 바 위치 계산
                    span = max(target_high - target_low, 1)
                    cur_pos = max(0, min(100, ((last_close - target_low) / span) * 100))
                    mean_pos = max(0, min(100, ((target_mean - target_low) / span) * 100))

                    st.markdown(
                        f"<div class='target-bar-bg'>"
                        f"<div class='target-marker' style='left:{cur_pos}%; background:#0F172A;' title='현재가'></div>"
                        f"<div class='target-marker' style='left:{mean_pos}%; background:#DC2626;' title='평균 목표가'></div>"
                        f"</div>"
                        f"<div style='display:flex; justify-content:space-between; font-size:12px; color:#64748B;'>"
                        f"<span>최저 {t_low_str}</span>"
                        f"<span>투자의견: <b style='color:#1B365D;'>{rec_key}</b> ({analyst_cnt or '-'}명)</span>"
                        f"<span>최고 {t_high_str}</span>"
                        f"</div>",
                        unsafe_allow_html=True,
                    )
                else:
                    st.info("Yahoo Finance에서 제공하는 애널리스트 목표가 컨센서스가 없습니다.")
                st.markdown("</div>", unsafe_allow_html=True)

            with bot_right:
                st.markdown("<div class='sub-card'><div class='sub-card-title'>📑 메인 재무제표 (연간 실적 요약)</div>", unsafe_allow_html=True)
                try:
                    fin = tk.financials
                    if fin is not None and not fin.empty:
                        years = [str(c.year) for c in fin.columns[:4]]
                        years_rev = list(reversed(years))

                        def get_fin_row(row_names):
                            for r in row_names:
                                if r in fin.index:
                                    vals = [fin.loc[r].iloc[i] for i in range(min(4, len(fin.columns)))]
                                    return list(reversed(vals))
                            return [None] * len(years_rev)

                        rev_vals = get_fin_row(["Total Revenue", "Operating Revenue"])
                        op_vals = get_fin_row(["Operating Income", "EBIT"])
                        ni_vals = get_fin_row(["Net Income", "Net Income Common Stockholders"])

                        header_cells = "".join([f"<th>{y}년</th>" for y in years_rev])
                        rev_cells = "".join([f"<td>{fmt_large_num(v, is_kr_stock)}</td>" for v in rev_vals])
                        op_cells = "".join([f"<td>{fmt_large_num(v, is_kr_stock)}</td>" for v in op_vals])
                        ni_cells = "".join([f"<td>{fmt_large_num(v, is_kr_stock)}</td>" for v in ni_vals])

                        opm_cells = ""
                        for rv, ov in zip(rev_vals, op_vals):
                            if rv and ov and not pd.isna(rv) and not pd.isna(ov) and rv != 0:
                                opm_cells += f"<td>{(ov / rv) * 100:.1f}%</td>"
                            else:
                                opm_cells += "<td>-</td>"

                        fin_html = (
                            "<div class='etf-table-wrap' style='margin-top:0;'>"
                            "<table class='etf-table'>"
                            f"<thead><tr><th>항목</th>{header_cells}</tr></thead>"
                            "<tbody>"
                            f"<tr><td class='col-name'>매출액</td>{rev_cells}</tr>"
                            f"<tr><td class='col-name'>영업이익</td>{op_cells}</tr>"
                            f"<tr><td class='col-name'>영업이익률</td>{opm_cells}</tr>"
                            f"<tr><td class='col-name'>당기순이익</td>{ni_cells}</tr>"
                            "</tbody></table></div>"
                        )
                        st.markdown(fin_html, unsafe_allow_html=True)
                    else:
                        st.info("연간 재무제표 데이터를 불러오지 못했습니다.")
                except Exception:
                    st.info("재무제표 데이터를 불러오는 중 오류가 발생했습니다.")
                st.markdown("</div>", unsafe_allow_html=True)

show_dashboard()















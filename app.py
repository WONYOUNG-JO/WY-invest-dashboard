import streamlit as st
import yfinance as yf
import requests
from datetime import datetime
from zoneinfo import ZoneInfo

st.set_page_config(page_title="Investment Dashboard (created by WY)", layout="wide")

# 시안 C: 미니멀 화이트 + 큰 그룹 박스(섹션별 외곽 프레임) CSS
st.markdown(
    """
    <style>
    /* 큰 그룹 프레임 (국내/미국/코인·금) */
    div[class*="st-key-group_kr"] {
        border: 1.5px solid #CBD5E1 !important;
        border-radius: 16px !important;
        padding: 18px 20px 14px 20px !important;
        background-color: #F8FAFC !important;
        margin-bottom: 18px !important;
    }
    div[class*="st-key-group_us"] {
        border: 1.5px solid #CBD5E1 !important;
        border-radius: 16px !important;
        padding: 18px 20px 14px 20px !important;
        background-color: #F8FAFC !important;
        margin-bottom: 18px !important;
    }
    div[class*="st-key-group_alt"] {
        border: 1.5px solid #CBD5E1 !important;
        border-radius: 16px !important;
        padding: 18px 20px 14px 20px !important;
        background-color: #F8FAFC !important;
        margin-bottom: 18px !important;
    }

    /* 내부 개별 카드: 미니멀 화이트 + 미세한 그림자 */
    div[class*="st-key-kr_box"],
    div[class*="st-key-us_box"],
    div[class*="st-key-alt_box"] {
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

    /* 섹션 알약(Pill) 배지 스타일 */
    .pill-badge {
        display: inline-block;
        padding: 5px 14px;
        border-radius: 999px;
        font-size: 14px;
        font-weight: 700;
        margin-bottom: 12px;
        letter-spacing: -0.2px;
    }
    .pill-kr {
        background-color: #1B365D;
        color: #FFFFFF;
    }
    .pill-us {
        background-color: #0F766E;
        color: #FFFFFF;
    }
    .pill-alt {
        background-color: #B45309;
        color: #FFFFFF;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# 제목: Investment Dashboard (작은 글씨로 created by WY)
st.markdown(
    "<h1 style='margin-bottom: 0.2rem;'>📈 Investment Dashboard "
    "<span style='font-size: 0.45em; font-weight: 400; color: #64748B;'>(created by WY)</span></h1>",
    unsafe_allow_html=True,
)
st.write("국내시장 · 미국시장 · 코인 및 금 핵심 지표를 **1분마다 자동으로** 업데이트합니다.")

# 수급 값에 따라 +는 파란색, -는 붉은색 HTML로 변환하는 함수
def colorize_supply(val_str):
    text = f"{val_str}억" if val_str not in ("-", "로딩 실패") else val_str
    if val_str.startswith("+"):
        return f"<span style='color:#0055FF; font-weight:600;'>{text}</span>"
    elif val_str.startswith("-"):
        return f"<span style='color:#E53935; font-weight:600;'>{text}</span>"
    return f"<span style='color:#666666;'>{text}</span>"

# 네이버 금융 모바일 API에서 코스피/코스닥 외국인·기관 수급을 가져오는 함수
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

# 한국 10년물 국채금리/대용 지표 가져오기 (FRED -> 야후 파이낸스 ETF 순)
def get_kr_10y_bond():
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    errors = []

    # 1차 시도: FRED(미국 연준) 공식 공개 CSV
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

    # 2차 시도: Yahoo Finance 국고채 10년 대표 ETF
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

# 1분(1m)마다 자동 갱신
@st.fragment(run_every="1m")
def show_dashboard():
    now_kst = datetime.now(ZoneInfo("Asia/Seoul")).strftime("%Y-%m-%d %H:%M:%S")
    col_time, col_btn = st.columns([4, 1])
    with col_time:
        st.caption(f"🕒 마지막 업데이트: {now_kst} (KST)")
    with col_btn:
        if st.button("🔄 지금 새로고침"):
            st.rerun(scope="fragment")

    # 지수/환율/금리/코인/금 데이터 가져오기 (공식 전일 종가 비교 방식)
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

    # 1. 국내시장 데이터
    kospi_val, kospi_diff, kospi_pct = fetch_price("^KS11")
    kosdaq_val, kosdaq_diff, kosdaq_pct = fetch_price("^KQ11")
    usdkrw_val, usdkrw_diff, usdkrw_pct = fetch_price("KRW=X")
    kr10y_title, kr10y_val_str, kr10y_delta_str, kr10y_src = get_kr_10y_bond()
    kospi_for, kospi_inst = get_krx_investor("KOSPI")
    kosdaq_for, kosdaq_inst = get_krx_investor("KOSDAQ")

    # 2. 미국시장 데이터
    nasdaq_val, nasdaq_diff, nasdaq_pct = fetch_price("^IXIC")
    sp500_val, sp500_diff, sp500_pct = fetch_price("^GSPC")
    dow_val, dow_diff, dow_pct = fetch_price("^DJI")
    tnx_val, tnx_diff, tnx_pct = fetch_price("^TNX")

    # 3. 코인 및 금 데이터
    btc_val, btc_diff, btc_pct = fetch_price("BTC-USD")
    eth_val, eth_diff, eth_pct = fetch_price("ETH-USD")
    xrp_val, xrp_diff, xrp_pct = fetch_price("XRP-USD")
    gold_val, gold_diff, gold_pct = fetch_price("GC=F")

    BOX_HEIGHT = 185

    # ==================== [그룹 1] 국내시장 ====================
    with st.container(border=True, key="group_kr"):
        st.markdown("<div class='pill-badge pill-kr'>🇰🇷 국내시장 (Korea Market & FX)</div>", unsafe_allow_html=True)
        r1_c1, r1_c2, r1_c3, r1_c4 = st.columns(4)

        with r1_c1:
            with st.container(border=True, height=BOX_HEIGHT, key="kr_box1"):
                if kospi_val is not None:
                    st.metric("코스피 지수", f"{kospi_val:,.2f}", f"{kospi_pct:+.2f}%")
                else:
                    st.metric("코스피 지수", "데이터 없음")
                st.markdown(
                    f"<div style='font-size:14px; line-height:1.5;'>"
                    f"<b>외국인:</b> {kospi_for}<br>"
                    f"<b>기관:</b> {kospi_inst}</div>",
                    unsafe_allow_html=True,
                )

        with r1_c2:
            with st.container(border=True, height=BOX_HEIGHT, key="kr_box2"):
                if kosdaq_val is not None:
                    st.metric("코스닥 지수", f"{kosdaq_val:,.2f}", f"{kosdaq_pct:+.2f}%")
                else:
                    st.metric("코스닥 지수", "데이터 없음")
                st.markdown(
                    f"<div style='font-size:14px; line-height:1.5;'>"
                    f"<b>외국인:</b> {kosdaq_for}<br>"
                    f"<b>기관:</b> {kosdaq_inst}</div>",
                    unsafe_allow_html=True,
                )

        with r1_c3:
            with st.container(border=True, height=BOX_HEIGHT, key="kr_box3"):
                if usdkrw_val is not None:
                    st.metric("원/달러 환율", f"{usdkrw_val:,.2f}원", f"{usdkrw_pct:+.2f}%")
                else:
                    st.metric("원/달러 환율", "데이터 없음")
                st.caption("USD/KRW 기준  \nYahoo Finance")

        with r1_c4:
            with st.container(border=True, height=BOX_HEIGHT, key="kr_box4"):
                if kr10y_delta_str is not None:
                    st.metric(kr10y_title, kr10y_val_str, kr10y_delta_str)
                else:
                    st.metric(kr10y_title, kr10y_val_str)
                st.caption(f"KR 10Y Treasury  \n{kr10y_src}")

    # ==================== [그룹 2] 미국시장 ====================
    with st.container(border=True, key="group_us"):
        st.markdown("<div class='pill-badge pill-us'>🇺🇸 미국시장 (US Market & Yield)</div>", unsafe_allow_html=True)
        r2_c1, r2_c2, r2_c3, r2_c4 = st.columns(4)

        with r2_c1:
            with st.container(border=True, height=BOX_HEIGHT, key="us_box1"):
                if nasdaq_val is not None:
                    st.metric("나스닥 (NASDAQ)", f"{nasdaq_val:,.2f}", f"{nasdaq_pct:+.2f}%")
                else:
                    st.metric("나스닥 (NASDAQ)", "데이터 없음")
                st.caption("NASDAQ Composite  \nYahoo Finance")

        with r2_c2:
            with st.container(border=True, height=BOX_HEIGHT, key="us_box2"):
                if sp500_val is not None:
                    st.metric("S&P 500", f"{sp500_val:,.2f}", f"{sp500_pct:+.2f}%")
                else:
                    st.metric("S&P 500", "데이터 없음")
                st.caption("S&P 500 Index  \nYahoo Finance")

        with r2_c3:
            with st.container(border=True, height=BOX_HEIGHT, key="us_box3"):
                if dow_val is not None:
                    st.metric("다우존스 (DOW)", f"{dow_val:,.2f}", f"{dow_pct:+.2f}%")
                else:
                    st.metric("다우존스 (DOW)", "데이터 없음")
                st.caption("Dow Jones Industrial Average  \nYahoo Finance")

        with r2_c4:
            with st.container(border=True, height=BOX_HEIGHT, key="us_box4"):
                if tnx_val is not None:
                    st.metric("미국 10년물 국채금리 (%)", f"{tnx_val:,.2f}%", f"{tnx_diff:+.2f}%p")
                else:
                    st.metric("미국 10년물 국채금리 (%)", "데이터 없음")
                st.caption("US 10Y Treasury Yield  \nYahoo Finance")

    # ==================== [그룹 3] 코인 및 금 ====================
    with st.container(border=True, key="group_alt"):
        st.markdown("<div class='pill-badge pill-alt'>🪙 코인 및 금 (Crypto & Gold)</div>", unsafe_allow_html=True)
        r3_c1, r3_c2, r3_c3, r3_c4 = st.columns(4)

        with r3_c1:
            with st.container(border=True, height=BOX_HEIGHT, key="alt_box1"):
                if btc_val is not None:
                    st.metric("비트코인 (BTC)", f"${btc_val:,.0f}", f"{btc_pct:+.2f}%")
                else:
                    st.metric("비트코인 (BTC)", "데이터 없음")
                st.caption("BTC/USD  \nYahoo Finance")

        with r3_c2:
            with st.container(border=True, height=BOX_HEIGHT, key="alt_box2"):
                if eth_val is not None:
                    st.metric("이더리움 (ETH)", f"${eth_val:,.2f}", f"{eth_pct:+.2f}%")
                else:
                    st.metric("이더리움 (ETH)", "데이터 없음")
                st.caption("ETH/USD  \nYahoo Finance")

        with r3_c3:
            with st.container(border=True, height=BOX_HEIGHT, key="alt_box3"):
                if xrp_val is not None:
                    st.metric("리플 (XRP)", f"${xrp_val:,.4f}", f"{xrp_pct:+.2f}%")
                else:
                    st.metric("리플 (XRP)", "데이터 없음")
                st.caption("XRP/USD  \nYahoo Finance")

        with r3_c4:
            with st.container(border=True, height=BOX_HEIGHT, key="alt_box4"):
                if gold_val is not None:
                    st.metric("금 선물 (Gold)", f"${gold_val:,.2f}", f"{gold_pct:+.2f}%")
                else:
                    st.metric("금 선물 (Gold)", "데이터 없음")
                st.caption("COMEX Gold Futures (oz)  \nYahoo Finance")

    st.divider()
    st.subheader("최근 6개월 필라델피아 반도체 지수 추이")
    sox_data = yf.Ticker("^SOX").history(period="6mo")["Close"]
    st.line_chart(sox_data)

show_dashboard()







import streamlit as st
import yfinance as yf
import pandas as pd
import requests
from datetime import datetime
from zoneinfo import ZoneInfo

st.set_page_config(page_title="Investment Dashboard (created by WY)", layout="wide")

# 시안 C: 미니멀 화이트 + 큰 그룹 박스(섹션별 외곽 프레임) CSS
st.markdown(
    """
    <style>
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
    </style>
    """,
    unsafe_allow_html=True,
)

# ==================== 관심 ETF list (퇴직연금 포트폴리오) ====================
# 형식: (종목명, 종목코드, WY_비중%)
# WY_비중%에 숫자를 넣으면 자동으로 색상이 채워집니다. (None = 미보유/공란)
# 기준: 20이상(녹색), 10이상(연두), 5이상(노랑), 5미만(주황)
WATCHLIST_ETFS = [
    ("TIGER 미국달러단기채권액티브", "329750.KS", None),
    ("ACE 미국30년국채액티브", "453850.KS", None),
    ("PLUS 자사주매입고배당주", "0098N0.KS", None),
    ("TIGER 지주회사", "307520.KS", None),
    ("TIGER 기술이전바이오액티브", "0015B0.KS", None),
    ("KODEX 삼성그룹", "102780.KS", None),
    ("PLUS AI반도체소부장액티브", "445290.KS", None),
    ("TIGER 반도체TOP10", "396500.KS", None),
    ("TIGER 코리아휴머노이드로봇산업", "499960.KS", None),
    ("TIGER 미국테크TOP10 INDXX", "381170.KS", None),
    ("KODEX 미국우주항공", "446720.KS", None),
    ("TIGER 미국S&P500배당귀족", "429000.KS", None),
    ("ACE KRX금현물", "411060.KS", None),
    ("PLUS 고배당주채권혼합", "251600.KS", None),
]

# 제목: Investment Dashboard (작은 글씨로 created by WY)
st.markdown(
    "<h1 style='margin-bottom: 0.2rem;'>📈 Investment Dashboard "
    "<span style='font-size: 0.45em; font-weight: 400; color: #64748B;'>(created by WY)</span></h1>",
    unsafe_allow_html=True,
)
st.write("상단 3개 탭을 눌러 엑셀 시트처럼 화면을 전환할 수 있습니다. 데이터는 **1분마다 자동으로** 업데이트됩니다.")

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

# 한국 10년물 국채금리/대용 지표 가져오기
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

# 관심 ETF 수익률 테이블 생성 함수 (현재가, 등락, 1주, 1달, 6달, 1년, WY 보유여부)
def build_etf_table(etf_list):
    rows = []
    for name, symbol, weight in etf_list:
        clean_code = symbol.replace(".KS", "").replace(".KQ", "")
        try:
            hist = yf.Ticker(symbol).history(period="14mo")["Close"].dropna()
            if len(hist) < 2:
                rows.append({
                    "종목명": name,
                    "코드": clean_code,
                    "현재가": "조회 불가",
                    "등락(전일대비)": None,
                    "1주일": None,
                    "1달": None,
                    "6달": None,
                    "1년": None,
                    "WY 보유여부": weight,
                })
                continue

            last = hist.iloc[-1]

            def calc_ret(days_back):
                if len(hist) > days_back:
                    prev = hist.iloc[-(days_back + 1)]
                    return ((last - prev) / prev) * 100
                return None

            # 거래일 기준 근사치: 전일(1), 1주(5), 1달(21), 6달(126), 1년(252)
            rows.append({
                "종목명": name,
                "코드": clean_code,
                "현재가": f"{last:,.0f}원",
                "등락(전일대비)": round(calc_ret(1), 2) if calc_ret(1) is not None else None,
                "1주일": round(calc_ret(5), 2) if calc_ret(5) is not None else None,
                "1달": round(calc_ret(21), 2) if calc_ret(21) is not None else None,
                "6달": round(calc_ret(126), 2) if calc_ret(126) is not None else None,
                "1년": round(calc_ret(252), 2) if calc_ret(252) is not None else None,
                "WY 보유여부": weight,
            })
        except Exception:
            rows.append({
                "종목명": name,
                "코드": clean_code,
                "현재가": "오류",
                "등락(전일대비)": None,
                "1주일": None,
                "1달": None,
                "6달": None,
                "1년": None,
                "WY 보유여부": weight,
            })
    return pd.DataFrame(rows)

# 수익률 색상 + WY 보유여부 색상(비중 기준) 스타일링 함수
def style_etf_table(df):
    if df.empty:
        return df

    ret_cols = ["등락(전일대비)", "1주일", "1달", "6달", "1년"]

    def color_ret(val):
        if pd.isna(val):
            return "color: #94A3B8;"
        if val > 0:
            return "color: #E53935; font-weight: 600;"
        elif val < 0:
            return "color: #0055FF; font-weight: 600;"
        return "color: #334155;"

    def color_weight(val):
        if pd.isna(val) or val is None or val <= 0:
            return "background-color: transparent; color: transparent;"
        elif val >= 20:
            return "background-color: #16A34A; color: #16A34A;"  # 녹색
        elif val >= 10:
            return "background-color: #84CC16; color: #84CC16;"  # 연두
        elif val >= 5:
            return "background-color: #FACC15; color: #FACC15;"  # 노랑
        else:
            return "background-color: #FB923C; color: #FB923C;"  # 주황

    return (
        df.style
        .map(color_ret, subset=ret_cols)
        .map(color_weight, subset=["WY 보유여부"])
        .format(
            {
                **{c: (lambda x: f"{x:+.2f}%" if pd.notna(x) else "-") for c in ret_cols},
                "WY 보유여부": (lambda x: "" if pd.isna(x) or x is None else f"{x:.0f}%"),
            }
        )
    )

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

    # ==================== 상단 3개 탭 (엑셀 시트 형태) ====================
    tab1, tab2, tab3 = st.tabs(["📊 주요 시장 지표", "⭐ 관심 ETF (퇴직연금)", "📈 상세 차트 (예정)"])

    # [시트 1] 기존 주요 시장 지표 화면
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

        st.divider()
        st.subheader("최근 6개월 필라델피아 반도체 지수 추이")
        sox_data = yf.Ticker("^SOX").history(period="6mo")["Close"]
        st.line_chart(sox_data)

    # [시트 2] 관심 ETF list (퇴직연금 포트폴리오)
    with tab2:
        st.subheader("⭐ 관심 ETF list (퇴직연금 포트폴리오)")
        st.caption(
            "거래일 기준 근사치: 1주일(5일) · 1달(21일) · 6달(126일) · 1년(252일) / "
            "**WY 보유여부 색상:** "
            "🟩 20% 이상 &nbsp;|&nbsp; "
            "🟢 10% 이상 &nbsp;|&nbsp; "
            "🟨 5% 이상 &nbsp;|&nbsp; "
            "🟧 5% 미만 &nbsp;|&nbsp; "
            "⬜ 미보유"
        )
        df_etfs = build_etf_table(WATCHLIST_ETFS)
        if not df_etfs.empty:
            st.dataframe(
                style_etf_table(df_etfs),
                use_container_width=True,
                hide_index=True,
                height=540,
            )
        else:
            st.info("관심 ETF 데이터를 불러오지 못했습니다.")

    # [시트 3] 상세 차트 (추후 확장 예정)
    with tab3:
        st.subheader("📈 상세 차트")
        st.info("2번째 탭 완성 후, 이곳에 선택 종목의 이동평균선·거래량·비교 차트 등을 추가할 예정입니다.")

show_dashboard()








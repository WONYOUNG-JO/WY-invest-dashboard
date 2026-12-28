import streamlit as st
import yfinance as yf
import requests
from datetime import datetime
from zoneinfo import ZoneInfo

st.set_page_config(page_title="Investment Dashboard (created by WY)", layout="wide")

# 박스 테두리를 두꺼운 네이비 색상으로 바꾸는 CSS (최신 Streamlit 버전 호환)
st.markdown(
    """
    <style>
    div[data-testid="stVerticalBlockBorderWrapper"],
    div[data-testid="stVerticalBlockBorderWrapper"] > div,
    .st-key-box1, .st-key-box2, .st-key-box3, .st-key-box4 {
        border: 2px solid #1B365D !important;
        border-radius: 10px !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# 제목: Investment Dashboard (작은 글씨로 created by WY)
st.markdown(
    "<h1 style='margin-bottom: 0.2rem;'>📈 Investment Dashboard "
    "<span style='font-size: 0.45em; font-weight: 400; color: #555555;'>(created by WY)</span></h1>",
    unsafe_allow_html=True,
)
st.write("야후 파이낸스 및 네이버 금융 데이터를 **1분마다 자동으로** 불러옵니다.")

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

    # 지수/환율/금리 데이터 가져오기 (공식 전일 종가 비교 방식)
    def fetch_price(symbol):
        ticker = yf.Ticker(symbol)
        hist = ticker.history(period="5d")
        if len(hist) >= 2:
            last = hist["Close"].iloc[-1]
            # 공식 전일 종가(previous_close)가 있으면 우선 사용
            prev = getattr(ticker.fast_info, "previous_close", None)
            if prev is None or prev == 0 or prev == last:
                # 같은 값이면 그 이전 거래일 종가 사용
                prev = hist["Close"].iloc[-2]
            diff = last - prev
            pct = (diff / prev) * 100
            return last, diff, pct
        return None, None, None

    kospi_val, kospi_diff, kospi_pct = fetch_price("^KS11")
    kosdaq_val, kosdaq_diff, kosdaq_pct = fetch_price("^KQ11")
    usdkrw_val, usdkrw_diff, usdkrw_pct = fetch_price("KRW=X")
    tnx_val, tnx_diff, tnx_pct = fetch_price("^TNX")

    kospi_for, kospi_inst = get_krx_investor("KOSPI")
    kosdaq_for, kosdaq_inst = get_krx_investor("KOSDAQ")

    # 4개의 박스(카드) 높이를 동일하게(height=195) 고정하여 여유 있게 배치
    BOX_HEIGHT = 195
    c1, c2, c3, c4 = st.columns(4)

    with c1:
        with st.container(border=True, height=BOX_HEIGHT, key="box1"):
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

    with c2:
        with st.container(border=True, height=BOX_HEIGHT, key="box2"):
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

    with c3:
        with st.container(border=True, height=BOX_HEIGHT, key="box3"):
            if usdkrw_val is not None:
                st.metric("원/달러 환율", f"{usdkrw_val:,.2f}원", f"{usdkrw_pct:+.2f}%")
            else:
                st.metric("원/달러 환율", "데이터 없음")
            st.caption("USD/KRW 기준  \nYahoo Finance")

    with c4:
        with st.container(border=True, height=BOX_HEIGHT, key="box4"):
            if tnx_val is not None:
                # 국채금리는 전일 대비 절대 변화폭(%p)으로 표기
                st.metric("미국 10년물 국채금리 (%)", f"{tnx_val:,.2f}%", f"{tnx_diff:+.2f}%p")
            else:
                st.metric("미국 10년물 국채금리 (%)", "데이터 없음")
            st.caption("US 10Y Treasury Yield  \nYahoo Finance")

    st.divider()
    st.subheader("최근 6개월 필라델피아 반도체 지수 추이")
    sox_data = yf.Ticker("^SOX").history(period="6mo")["Close"]
    st.line_chart(sox_data)

show_dashboard()

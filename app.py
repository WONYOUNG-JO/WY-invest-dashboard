import streamlit as st
import yfinance as yf
import requests
from bs4 import BeautifulSoup
from datetime import datetime
from zoneinfo import ZoneInfo

st.set_page_config(page_title="Investment Dashboard (created by WY)", layout="wide")

# 박스 테두리를 두꺼운 네이비 색상으로 바꾸는 CSS (8개 박스 모두 적용)
st.markdown(
    """
    <style>
    div[data-testid="stVerticalBlockBorderWrapper"],
    div[data-testid="stVerticalBlockBorderWrapper"] > div,
    .st-key-box1, .st-key-box2, .st-key-box3, .st-key-box4,
    .st-key-box5, .st-key-box6, .st-key-box7, .st-key-box8 {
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
st.write("야후 파이낸스, 네이버 금융 및 FRED 데이터를 **1분마다 자동으로** 불러옵니다.")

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

# 한국 10년물 국채금리(%) 및 전일/전월 대비(%p)를 가져오는 함수 (3단계 안전장치)
def get_kr_10y_bond():
    headers = {"User-Agent": "Mozilla/5.0"}

    # 1차 시도: 네이버 금융 모바일 API
    try:
        api_url = "https://m.stock.naver.com/api/marketindex/bond/IRR_GOVT10Y"
        res = requests.get(api_url, headers=headers, timeout=5)
        if res.status_code == 200:
            data = res.json()
            price_str = data.get("closePrice") or data.get("price") or data.get("nowVal")
            diff_str = data.get("fluctuations") or data.get("changeVal") or "0"
            if price_str is not None:
                val = float(str(price_str).replace(",", "").strip())
                diff = float(str(diff_str).replace(",", "").strip())
                compare_type = str(data.get("compareToPreviousPrice", {}).get("name", ""))
                if "FALLING" in compare_type.upper() or "DOWN" in compare_type.upper():
                    diff = -abs(diff)
                elif "RISING" in compare_type.upper() or "UP" in compare_type.upper():
                    diff = abs(diff)
                return val, diff, "Naver Finance"
    except Exception:
        pass

    # 2차 시도: 네이버 금융 PC 시장지표 페이지 HTML 파싱
    try:
        url = "https://finance.naver.com/marketindex/"
        res = requests.get(url, headers=headers, timeout=5)
        res.encoding = "euc-kr"
        soup = BeautifulSoup(res.text, "html.parser")
        for tr in soup.select("table.tbl_exchange tbody tr"):
            row_text = tr.get_text(" ", strip=True)
            if "국고채 10년" in row_text or "10년" in row_text:
                tds = tr.select("td")
                if len(tds) >= 2:
                    val = float(tds[0].get_text(strip=True).replace(",", ""))
                    diff_text = tds[1].get_text(strip=True).replace(",", "")
                    diff = float(diff_text)
                    if "하락" in tds[1].get_text() or "down" in str(tds[1]):
                        diff = -abs(diff)
                    return val, diff, "Naver Finance"
    except Exception:
        pass

    # 3차 시도: FRED(미국 연준) 공식 공개 CSV (해외 서버 차단 없음, 월간 기준)
    try:
        fred_url = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=IRLTLT01KRM156N"
        res = requests.get(fred_url, headers=headers, timeout=7)
        if res.status_code == 200:
            lines = [line.strip() for line in res.text.strip().split("\n") if line.strip() and not line.endswith(".")]
            if len(lines) >= 3:
                last_date, last_val = lines[-1].split(",")
                prev_date, prev_val = lines[-2].split(",")
                val = float(last_val)
                diff = val - float(prev_val)
                return val, diff, f"FRED (월간 {last_date[:7]})"
    except Exception:
        pass

    return None, None, "데이터 소스 확인 필요"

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
            prev = getattr(ticker.fast_info, "previous_close", None)
            if prev is None or prev == 0 or prev == last:
                prev = hist["Close"].iloc[-2]
            diff = last - prev
            pct = (diff / prev) * 100
            return last, diff, pct
        return None, None, None

    # 윗단(국내 & 환율) 데이터
    kospi_val, kospi_diff, kospi_pct = fetch_price("^KS11")
    kosdaq_val, kosdaq_diff, kosdaq_pct = fetch_price("^KQ11")
    usdkrw_val, usdkrw_diff, usdkrw_pct = fetch_price("KRW=X")
    kr10y_val, kr10y_diff, kr10y_src = get_kr_10y_bond()

    kospi_for, kospi_inst = get_krx_investor("KOSPI")
    kosdaq_for, kosdaq_inst = get_krx_investor("KOSDAQ")

    # 아랫단(미국) 데이터
    nasdaq_val, nasdaq_diff, nasdaq_pct = fetch_price("^IXIC")
    sp500_val, sp500_diff, sp500_pct = fetch_price("^GSPC")
    dow_val, dow_diff, dow_pct = fetch_price("^DJI")
    tnx_val, tnx_diff, tnx_pct = fetch_price("^TNX")

    BOX_HEIGHT = 195

    # [윗단] 4개 박스: 코스피, 코스닥, 원/달러 환율, 한국 10년물 국채금리
    r1_c1, r1_c2, r1_c3, r1_c4 = st.columns(4)

    with r1_c1:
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

    with r1_c2:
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

    with r1_c3:
        with st.container(border=True, height=BOX_HEIGHT, key="box3"):
            if usdkrw_val is not None:
                st.metric("원/달러 환율", f"{usdkrw_val:,.2f}원", f"{usdkrw_pct:+.2f}%")
            else:
                st.metric("원/달러 환율", "데이터 없음")
            st.caption("USD/KRW 기준  \nYahoo Finance")

    with r1_c4:
        with st.container(border=True, height=BOX_HEIGHT, key="box4"):
            if kr10y_val is not None:
                st.metric("한국 10년물 국채금리 (%)", f"{kr10y_val:,.2f}%", f"{kr10y_diff:+.2f}%p")
            else:
                st.metric("한국 10년물 국채금리 (%)", "데이터 없음")
            st.caption(f"KR 10Y Treasury Yield  \n{kr10y_src}")

    # [아랫단] 4개 박스: 나스닥, S&P500, 다우, 미국 10년물 국채금리
    r2_c1, r2_c2, r2_c3, r2_c4 = st.columns(4)

    with r2_c1:
        with st.container(border=True, height=BOX_HEIGHT, key="box5"):
            if nasdaq_val is not None:
                st.metric("나스닥 (NASDAQ)", f"{nasdaq_val:,.2f}", f"{nasdaq_pct:+.2f}%")
            else:
                st.metric("나스닥 (NASDAQ)", "데이터 없음")
            st.caption("NASDAQ Composite  \nYahoo Finance")

    with r2_c2:
        with st.container(border=True, height=BOX_HEIGHT, key="box6"):
            if sp500_val is not None:
                st.metric("S&P 500", f"{sp500_val:,.2f}", f"{sp500_pct:+.2f}%")
            else:
                st.metric("S&P 500", "데이터 없음")
            st.caption("S&P 500 Index  \nYahoo Finance")

    with r2_c3:
        with st.container(border=True, height=BOX_HEIGHT, key="box7"):
            if dow_val is not None:
                st.metric("다우존스 (DOW)", f"{dow_val:,.2f}", f"{dow_pct:+.2f}%")
            else:
                st.metric("다우존스 (DOW)", "데이터 없음")
            st.caption("Dow Jones Industrial Average  \nYahoo Finance")

    with r2_c4:
        with st.container(border=True, height=BOX_HEIGHT, key="box8"):
            if tnx_val is not None:
                st.metric("미국 10년물 국채금리 (%)", f"{tnx_val:,.2f}%", f"{tnx_diff:+.2f}%p")
            else:
                st.metric("미국 10년물 국채금리 (%)", "데이터 없음")
            st.caption("US 10Y Treasury Yield  \nYahoo Finance")

    st.divider()
    st.subheader("최근 6개월 필라델피아 반도체 지수 추이")
    sox_data = yf.Ticker("^SOX").history(period="6mo")["Close"]
    st.line_chart(sox_data)

show_dashboard()




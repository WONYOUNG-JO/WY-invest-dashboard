import streamlit as st
import yfinance as yf
import requests
from bs4 import BeautifulSoup
from datetime import datetime
from zoneinfo import ZoneInfo

st.set_page_config(page_title="WY - Investment Dashboard", layout="wide")
st.title("📈 WY - Investment Dashboard")
st.write("야후 파이낸스 및 네이버 금융 데이터를 **1분마다 자동으로** 불러옵니다.")

# 네이버 금융에서 코스피/코스닥 외국인·기관 수급을 가져오는 함수
def get_krx_investor(market_code="KOSPI"):
    url = f"https://finance.naver.com/sise/sise_index.naver?code={market_code}"
    headers = {"User-Agent": "Mozilla/5.0"}
    try:
        res = requests.get(url, headers=headers, timeout=5)
        res.encoding = "euc-kr"
        soup = BeautifulSoup(res.text, "html.parser")
        dl = soup.find("dl", {"class": "lst_kos_info"})
        if not dl:
            return "수급 확인 불가", "수급 확인 불가"
        
        dd_list = dl.find_all("dd")
        # dd[1]: 외국인, dd[2]: 기관 (네이버 금융 레이아웃 기준)
        foreign = dd_list[1].text.strip().replace("\n", "").replace("\t", "") if len(dd_list) > 1 else "-"
        inst = dd_list[2].text.strip().replace("\n", "").replace("\t", "") if len(dd_list) > 2 else "-"
        return foreign, inst
    except Exception:
        return "로딩 실패", "로딩 실패"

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

    # 지수/환율/금리 데이터 가져오기
    def fetch_price(symbol):
        data = yf.Ticker(symbol).history(period="5d")
        if len(data) >= 2:
            last = data["Close"].iloc[-1]
            prev = data["Close"].iloc[-2]
            pct = ((last - prev) / prev) * 100
            return last, pct
        return None, None

    kospi_val, kospi_pct = fetch_price("^KS11")
    kosdaq_val, kosdaq_pct = fetch_price("^KQ11")
    usdkrw_val, usdkrw_pct = fetch_price("KRW=X")
    tnx_val, tnx_pct = fetch_price("^TNX")

    kospi_for, kospi_inst = get_krx_investor("KOSPI")
    kosdaq_for, kosdaq_inst = get_krx_investor("KOSDAQ")

    # 4개의 박스(카드) 형태로 나란히 배치
    c1, c2, c3, c4 = st.columns(4)

    with c1:
        with st.container(border=True):
            if kospi_val is not None:
                st.metric("코스피 지수", f"{kospi_val:,.2f}", f"{kospi_pct:+.2f}%")
            else:
                st.metric("코스피 지수", "데이터 없음")
            st.caption(f"**외국인:** {kospi_for}  \n**기관:** {kospi_inst}")

    with c2:
        with st.container(border=True):
            if kosdaq_val is not None:
                st.metric("코스닥 지수", f"{kosdaq_val:,.2f}", f"{kosdaq_pct:+.2f}%")
            else:
                st.metric("코스닥 지수", "데이터 없음")
            st.caption(f"**외국인:** {kosdaq_for}  \n**기관:** {kosdaq_inst}")

    with c3:
        with st.container(border=True):
            if usdkrw_val is not None:
                st.metric("원/달러 환율", f"{usdkrw_val:,.2f}원", f"{usdkrw_pct:+.2f}%")
            else:
                st.metric("원/달러 환율", "데이터 없음")
            st.caption("USD/KRW 기준")

    with c4:
        with st.container(border=True):
            if tnx_val is not None:
                st.metric("미국 10년물 국채금리 (%)", f"{tnx_val:,.2f}%", f"{tnx_pct:+.2f}%")
            else:
                st.metric("미국 10년물 국채금리 (%)", "데이터 없음")
            st.caption("US 10Y Treasury Yield")

    st.divider()
    st.subheader("최근 6개월 필라델피아 반도체 지수 추이")
    sox_data = yf.Ticker("^SOX").history(period="6mo")["Close"]
    st.line_chart(sox_data)

show_dashboard()


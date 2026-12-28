import streamlit as st
import yfinance as yf
from datetime import datetime
from zoneinfo import ZoneInfo

st.set_page_config(page_title="Investment Dashboard by WY", layout="wide")
st.title("📈 Investment Dashboard by WY")
st.write("야후 파이낸스 데이터를 **1분마다 자동으로** 불러옵니다. (일부 시세는 15분 내외 지연될 수 있습니다.)")

# 1분(1m)마다 이 안의 내용만 자동으로 새로고침됩니다.
@st.fragment(run_every="1m")
def show_dashboard():
    # 한국 시간(KST) 기준 마지막 업데이트 시각 표시
    now_kst = datetime.now(ZoneInfo("Asia/Seoul")).strftime("%Y-%m-%d %H:%M:%S")
    col_time, col_btn = st.columns([4, 1])
    with col_time:
        st.caption(f"🕒 마지막 업데이트: {now_kst} (KST)")
    with col_btn:
        if st.button("🔄 지금 새로고침"):
            st.rerun(scope="fragment")

    # 보고 싶은 지표 목록 (티커: 표시 이름)
    tickers = {
        "KRW=X": "원/달러 환율",
        "^TNX": "미국 10년물 국채금리 (%)",
        "^SOX": "필라델피아 반도체 지수",
        "005930.KS": "삼성전자 (KRW)",
    }

    # 화면을 4칸으로 나누어 카드 형태로 표시
    cols = st.columns(4)
    for idx, (symbol, name) in enumerate(tickers.items()):
        data = yf.Ticker(symbol).history(period="5d")
        if len(data) >= 2:
            last_price = data["Close"].iloc[-1]
            prev_price = data["Close"].iloc[-2]
            diff = last_price - prev_price
            pct = (diff / prev_price) * 100
            cols[idx].metric(label=name, value=f"{last_price:,.2f}", delta=f"{pct:+.2f}%")

    st.subheader("최근 6개월 필라델피아 반도체 지수 추이")
    sox_data = yf.Ticker("^SOX").history(period="6mo")["Close"]
    st.line_chart(sox_data)

show_dashboard()


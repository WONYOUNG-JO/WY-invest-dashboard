import streamlit as st
import yfinance as yf

st.set_page_config(page_title="나만의 투자 대시보드", layout="wide")
st.title("📈 나만의 투자 지표 대시보드")
st.write("야후 파이낸스 데이터를 자동으로 불러오는 무료 대시보드입니다.")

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

import streamlit as st
import yfinance as yf
import requests
from datetime import datetime
from zoneinfo import ZoneInfo

st.set_page_config(page_title="WY - Investment Dashboard", layout="wide")

# 박스 테두리를 두꺼운 네이비 색상으로 바꾸는 CSS
st.markdown(
    """
    <style>
    div[data-testid="stVerticalBlockBorderWrapper"] {
        border: 2px solid #1B365D !important;
        border-radius: 10px !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("📈 WY - Investment Dashboard")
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
        data = res.json




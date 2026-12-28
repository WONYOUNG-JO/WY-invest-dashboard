import streamlit as st
import yfinance as yf
import pandas as pd
import requests
import re
import html
from bs4 import BeautifulSoup
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime
from zoneinfo import ZoneInfo

st.set_page_config(page_title="Investment Dashboard (created by WY)", layout="wide")

# 시안 C + 안 2(언더라인 리포트형, 3개 탭 동일 너비) + 컴팩트 관심종목 & 커스텀 테이블 CSS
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
        margin-bottom: 16px !important;
    }
    div[data-testid="stTabs"] [data-baseweb="tab"] {
        flex: 1 1 0px !important;
        justify-content: center !important;
        height: 46px !important;
        padding: 0px 12px 8px 12px !important;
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
    div[class*="st-key-alt_box"] {
        border: 1px solid #E2E8F0 !important;
        border-radius: 12px !important;
        background-color: #FFFFFF !important;
        box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04) !important;
        transition: transform 0.15s ease, box-shadow 0.15s ease;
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

    /* 강화된 커스텀 ETF / 재무제표 / 리포트 테이블 스타일 */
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
        border-bottom: 2px solid #0F172A;
        white-space: nowrap;
        letter-spacing: -0.2px;
    }
    table.etf-table thead th:first-child {
        text-align: left;
        padding-left: 12px;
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
    .rep-target {
        font-size: 12px;
        font-weight: 700;
        color: #0F172A;
        text-align: right !important;
        padding-right: 8px !important;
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

    .hold-dot {
        display: inline-block;
        width: 22px;
        height: 22px;
        border-radius: 6px;
        vertical-align: middle;
    }
    .hold-high { background-color: #16A34A; }   /* 10% 이상: 녹색 */
    .hold-mid  { background-color: #FACC15; }   /* 5% 이상: 노랑 */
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

# ==================== [탭 3] 관심종목 (개인투자) 8종 ====================
WATCHLIST_STOCKS = {
    "삼성전자": "005930.KS",
    "삼성전자우": "005935.KS",
    "경방": "000050.KS",
    "SK텔레콤": "017670.KS",
    "LS": "006260.KS",
    "셀트리온": "068270.KS",
    "현대위아": "011210.KS",
    "삼성전기": "009150.KS",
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
st.write("상단 3개 탭을 눌러 화면을 전환할 수 있습니다. 데이터는 **5분마다 자동으로** 업데이트됩니다.")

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

# 증권사명 정규화 (예: "IBK투자증권" -> "ibk", "하나증권" -> "하나")
def normalize_broker(name):
    s = str(name or "").strip().lower()
    for suf in ["투자증권", "금융투자", "증권", "리서치", "투자"]:
        s = s.replace(suf, "")
    return s.strip()

# FnGuide 컨센서스 조회: 증권사별 목표가 및 최고/최저 목표가 확보
def fetch_fnguide_consensus(clean_code):
    out = {"high": None, "low": None, "broker_targets": {}}
    url = f"https://comp.fnguide.com/SVO2/ASP/SVD_Consensus.asp?pGB=1&gicode=A{clean_code}"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Referer": "https://comp.fnguide.com/",
    }
    try:
        res = requests.get(url, headers=headers, timeout=5)
        if res.status_code != 200:
            return out
        res.encoding = "utf-8"
        soup = BeautifulSoup(res.text, "html.parser")
        targets = []

        # 테이블에서 증권사별 목표주가 추출
        for tr in soup.select("table tr"):
            tds = [td.get_text(" ", strip=True) for td in tr.select("td")]
            if len(tds) >= 3:
                # 증권사 이름이 포함된 행 탐색
                broker_cell = None
                price_val = None
                for idx, txt in enumerate(tds[:3]):
                    if any(k in txt for k in ["증권", "투자", "금융", "메리츠", "키움", "하나", "삼성", "미래", "한국", "NH", "KB", "신한", "유진", "대신", "교보", "현대", "흥국", "다올", "SK", "LS", "IBK", "DS", "iM", "BNK", "DB", "한화", "유안타", "상상인"]):
                        broker_cell = txt
                        break
                if broker_cell:
                    for txt in tds:
                        m = re.fullmatch(r"([0-9]{1,3}(?:,[0-9]{3})+)", txt.strip())
                        if m:
                            val = float(m.group(1).replace(",", ""))
                            if val >= 1000:
                                price_val = val
                                break
                    if price_val:
                        targets.append(price_val)
                        norm = normalize_broker(broker_cell)
                        if norm and norm not in out["broker_targets"]:
                            out["broker_targets"][norm] = price_val

        # 본문 텍스트에서 최고/최저 목표주가 직접 탐색
        plain = soup.get_text(" ", strip=True)
        m_hi = re.search(r"최고[^0-9]{0,15}([0-9,]{4,10})", plain)
        m_lo = re.search(r"최저[^0-9]{0,15}([0-9,]{4,10})", plain)
        if m_hi:
            v = float(m_hi.group(1).replace(",", ""))
            if v >= 1000:
                out["high"] = v
        if m_lo:
            v = float(m_lo.group(1).replace(",", ""))
            if v >= 1000:
                out["low"] = v

        if targets:
            if out["high"] is None:
                out["high"] = max(targets)
            if out["low"] is None:
                out["low"] = min(targets)
    except Exception:
        pass
    return out

# 개별 리포트 목표가 추출 (네이버 원문 폴백)
def extract_report_target_price(rid):
    if not rid:
        return None
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Referer": "https://finance.naver.com/",
    }
    try:
        p_url = f"https://finance.naver.com/research/company_read.naver?nid={rid}"
        p_res = requests.get(p_url, headers=headers, timeout=2.5)
        if p_res.status_code == 200:
            html_text = p_res.content.decode("euc-kr", errors="ignore")
            if "목표가" not in html_text:
                html_text = p_res.content.decode("utf-8", errors="ignore")
            plain = html.unescape(re.sub(r"<[^>]+>", " ", html_text))
            m = re.search(r"목표가[^0-9]{0,25}([0-9,]{4,10})", plain)
            if m:
                val = float(m.group(1).replace(",", ""))
                if val > 0:
                    return val
    except Exception:
        pass
    return None

# 네이버 금융 + FnGuide: 시총·PER·PBR·배당률·목표가(평균/최고/최저)·개별 리포트 조회
def fetch_naver_stock_summary(clean_code):
    headers = {"User-Agent": "Mozilla/5.0"}
    out = {
        "market_cap": None,
        "per": None,
        "pbr": None,
        "div_yield": None,
        "target_mean": None,
        "target_high": None,
        "target_low": None,
        "rec_text": None,
        "report_date": None,
        "reports": [],
    }

    # FnGuide에서 최고/최저 및 증권사별 목표가 확보
    fn_cons = fetch_fnguide_consensus(clean_code)
    out["target_high"] = fn_cons.get("high")
    out["target_low"] = fn_cons.get("low")
    broker_map = fn_cons.get("broker_targets") or {}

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

            # 모바일 integration API의 researches 리스트에서 개별 리포트 추출
            researches = data.get("researches") or []
            if isinstance(researches, list):
                for r in researches[:5]:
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

                    # 1) API 필드 → 2) FnGuide 증권사 매칭 → 3) 네이버 원문 폴백
                    target_val = None
                    raw_tp = r.get("goalPrice") or r.get("targetPrice") or r.get("priceTarget")
                    if raw_tp:
                        try:
                            target_val = float(str(raw_tp).replace(",", ""))
                        except Exception:
                            target_val = None

                    if target_val is None and broker != "-":
                        norm_b = normalize_broker(broker)
                        if norm_b in broker_map:
                            target_val = broker_map[norm_b]

                    if target_val is None and rid:
                        target_val = extract_report_target_price(rid)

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
                            "target": target_val,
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

    html_out = (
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
    return html_out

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

# ==================== 메인 대시보드 (5분마다 자동 갱신) ====================
@st.fragment(run_every="5m")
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

    # ==================== [시트 3] 관심종목 (개인투자) ====================
    with tab3:
        # 1) 상단 컴팩트 컨트롤 바 (종목 선택 + 일/주/월봉 선택 + 기간 선택)
        ctrl_l, ctrl_m, ctrl_r = st.columns([3.4, 0.75, 0.75])
        with ctrl_l:
            selected_name = st.radio(
                "종목 선택",
                list(WATCHLIST_STOCKS.keys()),
                horizontal=True,
                label_visibility="collapsed",
                key="tab3_stock_radio",
            )
        with ctrl_m:
            chart_interval_label = st.selectbox(
                "봉 단위",
                ["일봉", "주봉", "월봉"],
                index=0,
                label_visibility="collapsed",
                key="tab3_chart_interval",
            )
        with ctrl_r:
            chart_period = st.selectbox(
                "기간",
                ["6mo", "1y", "2y", "5y", "10y"],
                index=1,
                label_visibility="collapsed",
                key="tab3_chart_period",
            )

        ticker_sym = WATCHLIST_STOCKS[selected_name]
        clean_code = ticker_sym.replace(".KS", "").replace(".KQ", "")
        is_kr_stock = ticker_sym.endswith((".KS", ".KQ"))
        tk = yf.Ticker(ticker_sym)

        try:
            info = tk.info or {}
        except Exception:
            info = {}

        naver_sum = fetch_naver_stock_summary(clean_code) if is_kr_stock else {}

        # 상단 지표용 최신 일봉 데이터 (1y)
        daily_hist = tk.history(period="1y", interval="1d")

        # 차트용 데이터 (이평선 120 계산을 위해 넉넉히 조회 후 선택 기간으로 자름)
        interval_map = {"일봉": ("1d", "일"), "주봉": ("1wk", "주"), "월봉": ("1mo", "월")}
        yf_interval, ma_unit = interval_map[chart_interval_label]

        if chart_interval_label == "일봉":
            fetch_per = "1y" if chart_period == "6mo" else chart_period
            chart_hist = daily_hist.copy() if fetch_per == "1y" else tk.history(period=fetch_per, interval="1d")
            slice_bars = {"6mo": 126, "1y": 252, "2y": 504, "5y": 1260, "10y": 2520}[chart_period]
        elif chart_interval_label == "주봉":
            fetch_per = "5y" if chart_period in ("6mo", "1y", "2y") else "max"
            chart_hist = tk.history(period=fetch_per, interval="1wk")
            slice_bars = {"6mo": 26, "1y": 52, "2y": 104, "5y": 260, "10y": 520}[chart_period]
        else:  # 월봉
            chart_hist = tk.history(period="max", interval="1mo")
            slice_bars = {"6mo": 12, "1y": 24, "2y": 36, "5y": 60, "10y": 120}[chart_period]

        if daily_hist.empty or len(daily_hist) < 2 or chart_hist.empty:
            st.warning(f"{selected_name} ({ticker_sym}) 데이터를 불러오지 못했습니다.")
        else:
            last_close = daily_hist["Close"].iloc[-1]
            prev_close = daily_hist["Close"].iloc[-2]
            day_pct = ((last_close - prev_close) / prev_close) * 100
            day_vol = daily_hist["Volume"].iloc[-1]

            # 52주 최고 / 최저
            w52_high = info.get("fiftyTwoWeekHigh") or daily_hist["High"].tail(252).max()
            w52_low = info.get("fiftyTwoWeekLow") or daily_hist["Low"].tail(252).min()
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

            # 2) 핵심 지표 6개 컴팩트 카드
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

            # 3) 인터랙티브 캔들 차트 (일/주/월봉 + 5·10·20·40·60·120 이평선 고정) + 거래량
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
                        line=dict(color=color, width=1.4),
                    ),
                    row=1, col=1,
                )
            vol_colors = ["#DC2626" if c >= o else "#2563EB" for c, o in zip(plot_df["Close"], plot_df["Open"])]
            fig.add_trace(
                go.Bar(x=plot_df.index, y=plot_df["Volume"], name="거래량", marker_color=vol_colors, opacity=0.65),
                row=2, col=1,
            )
            fig.update_layout(
                title=dict(
                    text=f"{selected_name} ({clean_code}) {chart_interval_label} · 이평선(5·10·20·40·60·120{ma_unit})",
                    font=dict(size=14, color="#1B365D"),
                ),
                height=420,
                template="plotly_white",
                xaxis_rangeslider_visible=False,
                hovermode="x unified",
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1, font=dict(size=11)),
                margin=dict(l=15, r=15, t=42, b=15),
            )
            st.plotly_chart(fig, use_container_width=True)

            # 4) 하단 2단 구성: 두 박스의 높이를 445px로 동일하게 맞춤
            BOT_BOX_HEIGHT = 445
            bot_left, bot_right = st.columns([1.08, 1.42])

            with bot_left:
                with st.container(border=True, height=BOT_BOX_HEIGHT, key="sub_card_box_cons"):
                    st.markdown(
                        "<div class='sub-card-title'>🎯 애널리스트 목표가격 & 리포트 "
                        "<span class='sub-card-note'>(최근 3개월 기준)</span></div>",
                        unsafe_allow_html=True,
                    )
                    reports = naver_sum.get("reports") or []
                    rep_targets = [r["target"] for r in reports if r.get("target")]

                    try:
                        apt = tk.analyst_price_targets or {}
                    except Exception:
                        apt = {}

                    target_mean = info.get("targetMeanPrice") or apt.get("mean") or naver_sum.get("target_mean")
                    target_high = info.get("targetHighPrice") or apt.get("high") or naver_sum.get("target_high") or (max(rep_targets) if rep_targets else None)
                    target_low = info.get("targetLowPrice") or apt.get("low") or naver_sum.get("target_low") or (min(rep_targets) if rep_targets else None)
                    analyst_cnt = info.get("numberOfAnalystOpinions")
                    rec_key = info.get("recommendationKey")
                    rec_str = str(rec_key).upper().replace("_", " ") if rec_key else (naver_sum.get("rec_text") or "-")
                    report_date = naver_sum.get("report_date")

                    if target_mean:
                        upside = ((target_mean - last_close) / last_close) * 100
                        t_mean_str = f"{target_mean:,.0f}원" if is_kr_stock else f"${target_mean:,.2f}"
                        t_high_str = f"{target_high:,.0f}원" if (target_high and is_kr_stock) else (f"${target_high:,.2f}" if target_high else "-")
                        t_low_str = f"{target_low:,.0f}원" if (target_low and is_kr_stock) else (f"${target_low:,.2f}" if target_low else "-")

                        c_t1, c_t2, c_t3 = st.columns(3)
                        c_t1.metric("평균 목표가", t_mean_str, f"{upside:+.1f}%")
                        c_t2.metric("최고", t_high_str)
                        c_t3.metric("최저", t_low_str)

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
                        meta_parts = [f"컨센서스: **{rec_str}**"]
                        if analyst_cnt:
                            meta_parts.append(f"({analyst_cnt}건)")
                        if report_date:
                            meta_parts.append(f"· 최근: {report_date}")
                        st.caption(" ".join(meta_parts))
                    else:
                        st.info("최근 3개월 기준 목표가 컨센서스 데이터가 없습니다.")

                    # 개별 증권사 애널리스트 리포트 목록 테이블 (날짜 · 증권사 · 목표가 · 리포트 링크)
                    if reports:
                        rep_rows = ""
                        for rp in reports[:5]:
                            full_title = rp.get("title", "-")
                            title_short = full_title[:14] + "…" if len(full_title) > 14 else full_title
                            tp_str = f"{rp['target']:,.0f}원" if rp.get("target") else "-"
                            url = rp.get("url", "#")
                            rep_rows += (
                                f"<tr>"
                                f"<td class='rep-date'>{rp['date']}</td>"
                                f"<td class='rep-broker'>{rp['broker']}</td>"
                                f"<td class='rep-target'>{tp_str}</td>"
                                f"<td style='text-align:left; padding-left:8px;'>"
                                f"<a class='rep-link' href='{url}' target='_blank' rel='noopener noreferrer' title='{full_title}'>{title_short}</a>"
                                f"</td>"
                                f"</tr>"
                            )
                        st.markdown(
                            "<div class='etf-table-wrap' style='margin-top:8px;'>"
                            "<table class='etf-table rep-table'>"
                            "<thead><tr><th>날짜</th><th>증권사</th><th>목표가</th><th style='text-align:left; padding-left:8px;'>리포트 (클릭)</th></tr></thead>"
                            f"<tbody>{rep_rows}</tbody>"
                            "</table></div>",
                            unsafe_allow_html=True,
                        )

            with bot_right:
                with st.container(border=True, height=BOT_BOX_HEIGHT, key="sub_card_box_fin"):
                    fin_h1, fin_h2 = st.columns([2, 1])
                    with fin_h1:
                        st.markdown("<div class='sub-card-title' style='margin-bottom:0;'>📑 주요 재무제표</div>", unsafe_allow_html=True)
                    with fin_h2:
                        fin_mode = st.radio(
                            "재무 기간",
                            ["연간", "분기"],
                            horizontal=True,
                            label_visibility="collapsed",
                            key="tab3_fin_mode",
                        )

                    try:
                        if fin_mode == "연간":
                            inc_df = tk.financials
                            bs_df = tk.balance_sheet
                        else:
                            inc_df = tk.quarterly_financials
                            bs_df = tk.quarterly_balance_sheet

                        if inc_df is not None and not inc_df.empty:
                            max_cols = min(4, len(inc_df.columns))
                            col_indices = list(reversed(range(max_cols)))
                            if fin_mode == "연간":
                                headers = [f"{inc_df.columns[i].year}년" for i in col_indices]
                            else:
                                headers = [f"{inc_df.columns[i].strftime('%y.%m')}" for i in col_indices]

                            rev_cells = op_cells = opm_cells = ni_cells = npm_cells = debt_cells = res_cells = ""
                            for i in col_indices:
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

                            header_html = "".join([f"<th>{h}</th>" for h in headers])
                            div_cells = "".join([f"<td>{div_str}</td>" for _ in col_indices])

                            fin_html = (
                                "<div class='etf-table-wrap'>"
                                "<table class='etf-table'>"
                                f"<thead><tr><th>항목</th>{header_html}</tr></thead>"
                                "<tbody>"
                                f"<tr><td class='col-name'>매출액</td>{rev_cells}</tr>"
                                f"<tr><td class='col-name'>영업이익</td>{op_cells}</tr>"
                                f"<tr><td class='col-name'>영업이익률</td>{opm_cells}</tr>"
                                f"<tr><td class='col-name'>당기순이익</td>{ni_cells}</tr>"
                                f"<tr><td class='col-name'>순이익률</td>{npm_cells}</tr>"
                                f"<tr><td class='col-name'>부채비율</td>{debt_cells}</tr>"
                                f"<tr><td class='col-name'>유보율</td>{res_cells}</tr>"
                                f"<tr><td class='col-name'>배당수익률 (현재)</td>{div_cells}</tr>"
                                "</tbody></table></div>"
                            )
                            st.markdown(fin_html, unsafe_allow_html=True)
                        else:
                            st.info(f"{fin_mode} 재무제표 데이터를 불러오지 못했습니다.")
                    except Exception:
                        st.info("재무제표 데이터를 불러오는 중 오류가 발생했습니다.")

show_dashboard()

























import http.cookiejar
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone

OUT_PATH = "assets/kr_liquidity.json"
KST = timezone(timedelta(hours=9))
NOW_KST = datetime.now(KST)
TODAY = NOW_KST.date()

API_KEY = os.environ.get("ECOS_API_KEY", "").strip().strip('"').strip("'")
if not API_KEY:
    print("[ERROR] ECOS_API_KEY 환경변수가 비어 있습니다.", flush=True)
    sys.exit(1)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
}


def mask(text):
    return str(text).replace(API_KEY, "***")


def parse_num(val):
    if val is None:
        return None
    s = str(val).replace(",", "").strip()
    if s in ("", "-", "N/A", "null", "None"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def norm_date(val):
    if val is None:
        return None
    s = re.sub(r"[^\d]", "", str(val).strip())
    if len(s) == 8 and s.startswith("20"):
        return f"{s[:4]}-{s[4:6]}-{s[6:8]}"
    if len(s) == 6 and s.startswith("20"):
        return f"{s[:4]}-{s[4:6]}"
    return None


def shift_ym(ym, delta_months):
    y, m = int(ym[:4]), int(ym[5:7])
    total = y * 12 + (m - 1) + delta_months
    return f"{total // 12:04d}-{total % 12 + 1:02d}"


def load_prev_json():
    if not os.path.exists(OUT_PATH):
        return {}
    try:
        with open(OUT_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


# ==================== 1. 한국은행 ECOS 수집 ====================
def fetch_ecos(stat_code, cycle, start_t, end_t, item_code):
    url = (
        f"https://ecos.bok.or.kr/api/StatisticSearch/{API_KEY}/json/kr/1/10000/"
        f"{stat_code}/{cycle}/{start_t}/{end_t}/{item_code}"
    )
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
    except Exception as e:
        raise RuntimeError(f"ECOS {stat_code}/{item_code} 요청 실패: {mask(e)}")

    if "StatisticSearch" not in data:
        raise RuntimeError(f"ECOS {stat_code}/{item_code} 응답 오류: {mask(data)[:220]}")

    rows = data["StatisticSearch"].get("row") or []
    out = {}
    for r in rows:
        t = str(r.get("TIME") or "").strip()
        v = parse_num(r.get("DATA_VALUE"))
        if not t or v is None:
            continue
        out[t] = v
    print(f"[OK] ECOS {stat_code}/{item_code} ({cycle}): {len(out)}건", flush=True)
    return out


def fetch_ecos_bundle():
    end_ym = NOW_KST.strftime("%Y%m")
    end_ymd = NOW_KST.strftime("%Y%m%d")
    end_q = f"{TODAY.year}Q{(TODAY.month - 1) // 3 + 1}"
    rate_start = f"{TODAY.year - 2}0101"

    m2_raw = fetch_ecos("161Y005", "M", "201401", end_ym, "BBHS00")       # M2 평잔, 계절조정 (십억원)
    m1_raw = fetch_ecos("161Y001", "M", "201401", end_ym, "BBLS00")       # M1 평잔, 계절조정 (십억원)
    gdp_raw = fetch_ecos("200Y109", "Q", "2014Q1", end_q, "10601")        # 명목 GDP 분기, 원계열 (십억원)
    base_raw = fetch_ecos("722Y001", "D", rate_start, end_ymd, "0101000") # 한국은행 기준금리 (연%)
    ktb3_raw = fetch_ecos("817Y002", "D", rate_start, end_ymd, "010200000")
    ktb10_raw = fetch_ecos("817Y002", "D", rate_start, end_ymd, "010210000")
    aa_raw = fetch_ecos("817Y002", "D", rate_start, end_ymd, "010300000")
    bbb_raw = fetch_ecos("817Y002", "D", rate_start, end_ymd, "010320000")

    m2 = {f"{k[:4]}-{k[4:6]}": v for k, v in m2_raw.items() if len(k) == 6}
    m1 = {f"{k[:4]}-{k[4:6]}": v for k, v in m1_raw.items() if len(k) == 6}

    # 분기 명목 GDP → 연속 4분기 누적(TTM, 연율화) 계산
    gdp_q = {}
    for k, v in gdp_raw.items():
        m = re.match(r"^(\d{4})Q([1-4])$", k)
        if m:
            y, q = int(m.group(1)), int(m.group(2))
            gdp_q[y * 4 + (q - 1)] = v

    q_end_md = {1: "03-31", 2: "06-30", 3: "09-30", 4: "12-31"}
    gdp_ttm = []
    for idx in sorted(gdp_q.keys()):
        if all((idx - k) in gdp_q for k in range(4)):
            y, q = idx // 4, (idx % 4) + 1
            ttm_val = sum(gdp_q[idx - k] for k in range(4))
            gdp_ttm.append((f"{y:04d}-{q_end_md[q]}", f"{y:04d}Q{q}", ttm_val))

    def norm_daily(d):
        return {f"{k[:4]}-{k[4:6]}-{k[6:8]}": v for k, v in d.items() if len(k) == 8}

    return {
        "m2": m2,
        "m1": m1,
        "gdp_ttm": gdp_ttm,
        "base": norm_daily(base_raw),
        "ktb3": norm_daily(ktb3_raw),
        "ktb10": norm_daily(ktb10_raw),
        "aa": norm_daily(aa_raw),
        "bbb": norm_daily(bbb_raw),
    }


# ==================== 2. KRX 시가총액 수집 (2015~현재) ====================
def fetch_krx_monthly_mktcap(start_year=2015):
    cj = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    req0 = urllib.request.Request(
        "https://data.krx.co.kr/contents/MDC/MAIN/main/index.cmd", headers=HEADERS
    )
    with opener.open(req0, timeout=15) as r0:
        r0.read()

    krx_headers = {
        **HEADERS,
        "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        "Origin": "https://data.krx.co.kr",
        "Referer": "https://data.krx.co.kr/contents/MDC/MDI/mdiLoader/index.cmd?menuId=MDC0201010101",
        "X-Requested-With": "XMLHttpRequest",
    }

    def post_range(ind_idx, strt_dd, end_dd):
        payload = {
            "bld": "dbms/MDC/STAT/standard/MDCSTAT00301",
            "indIdx": ind_idx,
            "indIdx2": "001",
            "strtDd": strt_dd,
            "endDd": end_dd,
        }
        data = urllib.parse.urlencode(payload).encode("utf-8")
        for attempt in range(2):
            try:
                req = urllib.request.Request(
                    "https://data.krx.co.kr/comm/bldAttendant/getJsonData.cmd",
                    data=data,
                    headers=krx_headers,
                    method="POST",
                )
                with opener.open(req, timeout=20) as resp:
                    res = json.loads(resp.read().decode("utf-8", errors="replace"))
                    return res.get("output") or []
            except Exception as e:
                if attempt == 0:
                    time.sleep(1.2)
                else:
                    raise e

    def fetch_market(label, ind_idx):
        daily = {}
        y = start_year
        while y <= TODAY.year:
            end_y = min(y + 1, TODAY.year)
            strt_dd = f"{y}0101"
            end_dd = TODAY.strftime("%Y%m%d") if end_y == TODAY.year else f"{end_y}1231"
            rows = post_range(ind_idx, strt_dd, end_dd)
            for r in rows:
                d = norm_date(r.get("TRD_DD"))
                cap = parse_num(r.get("MKTCAP"))
                if d and cap and cap > 0:
                    daily[d] = cap
            time.sleep(0.35)
            y += 2
        print(f"[OK] KRX {label}: {len(daily)}거래일", flush=True)
        return daily

    kospi = fetch_market("KOSPI", "1")
    kosdaq = fetch_market("KOSDAQ", "2")
    common_dates = sorted(set(kospi.keys()) & set(kosdaq.keys()))
    if not common_dates:
        raise RuntimeError("KRX KOSPI/KOSDAQ 공통 거래일 데이터가 비어 있습니다.")

    monthly = {}
    for d in common_dates:
        ym = d[:7]
        total_bn = (kospi[d] + kosdaq[d]) / 1e9  # 원 → 십억원
        monthly[ym] = (d, total_bn)

    latest_date = common_dates[-1]
    latest_tril = (kospi[latest_date] + kosdaq[latest_date]) / 1e12
    print(
        f"[OK] KRX 월말 시총 생성: {len(monthly)}개월 (최신 {latest_date}: 합산 {latest_tril:,.1f}조원)",
        flush=True,
    )
    return monthly, latest_date, latest_tril


# ==================== 3. 네이버 증시자금동향(예탁금·신용잔고) 수집 ====================
def _extract_deposit_rows(obj, depth=0):
    if depth > 6:
        return []
    if isinstance(obj, list) and obj and isinstance(obj[0], dict):
        if any("customerDeposit" in row for row in obj[:5]):
            return obj
        for item in obj:
            found = _extract_deposit_rows(item, depth + 1)
            if found:
                return found
    elif isinstance(obj, dict):
        for v in obj.values():
            found = _extract_deposit_rows(v, depth + 1)
            if found:
                return found
    return []


def _extract_row_date(row):
    for key in (
        "bizdate", "baseDate", "date", "localTradedAt",
        "trdDd", "stdDt", "dt", "ymd", "marketDate", "tradeDate", "bsnDt",
    ):
        if key in row:
            d = norm_date(row.get(key))
            if d and len(d) == 10:
                return d
    for k, v in row.items():
        if isinstance(v, (str, int)):
            s = str(v).strip()
            if re.match(r"^20\d{2}[-./]?\d{2}[-./]?\d{2}$", s):
                d = norm_date(s)
                if d and len(d) == 10:
                    return d
    return None


def fetch_naver_deposit():
    dep_headers = {
        **HEADERS,
        "Accept": "application/json, text/plain, */*",
        "Referer": "https://stock.naver.com/market/stock/kr/deposit",
    }
    candidates = [
        "https://stock.naver.com/api/domestic/market/trendDeposit",
        "https://stock.naver.com/api/domestic/market/trendDeposit?page=1&pageSize=20",
        "https://stock.naver.com/api/domestic/market/trendDeposit?page=1&size=20",
        "https://stock.naver.com/api/domestic/market/trendDeposit?startIdx=0&pageSize=20",
        "https://m.stock.naver.com/api/domestic/market/trendDeposit",
        "https://m.stock.naver.com/api/domestic/market/trendDeposit?page=1&pageSize=20",
        "https://m.stock.naver.com/front-api/domestic/market/trendDeposit",
        "https://stock.naver.com/api/domestic/market/trendDeposit/chart",
        "https://m.stock.naver.com/api/domestic/market/trendDeposit/chart",
    ]
    for url in candidates:
        try:
            req = urllib.request.Request(url, headers=dep_headers)
            with urllib.request.urlopen(req, timeout=12) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                status = resp.status
        except urllib.error.HTTPError as e:
            print(f"[INFO] Deposit 후보 HTTP {e.code}: {url}", flush=True)
            continue
        except Exception as e:
            print(f"[INFO] Deposit 후보 실패 ({e}): {url}", flush=True)
            continue

        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            print(f"[INFO] Deposit 비JSON 응답(HTTP {status}): {url} | {raw[:160]}", flush=True)
            continue

        rows = _extract_deposit_rows(data)
        if not rows:
            preview = re.sub(r"\s+", " ", raw)[:300]
            print(f"[INFO] Deposit JSON 응답 확인(파싱 미일치, HTTP {status}): {url} | {preview}", flush=True)
            continue

        parsed = []
        for r in rows:
            d = _extract_row_date(r)
            dep = parse_num(r.get("customerDeposit"))
            cred = parse_num(r.get("creditLoan"))
            dep_diff = parse_num(r.get("customerDepositDiff"))
            cred_diff = parse_num(r.get("creditLoanDiff"))
            if d and dep is not None and cred is not None and dep > 0:
                parsed.append({
                    "date": d,
                    "dep_eok": dep,
                    "dep_diff_eok": dep_diff,
                    "cred_eok": cred,
                    "cred_diff_eok": cred_diff,
                })

        if parsed:
            parsed.sort(key=lambda x: x["date"], reverse=True)
            print(f"[OK] Deposit 성공: {url} | {len(parsed)}건 | 최신={parsed[0]}", flush=True)
            print(f"[INFO] Deposit 원본 1행 샘플: {json.dumps(rows[0], ensure_ascii=False)[:300]}", flush=True)
            return parsed

        print(f"[INFO] Deposit 행 발견했으나 날짜/수치 추출 실패: {json.dumps(rows[0], ensure_ascii=False)[:260]}", flush=True)

    return None


def main():
    prev = load_prev_json()
    ecos = fetch_ecos_bundle()

    # ---------- 카드 1: 한국 M2 YoY ----------
    m2 = ecos["m2"]
    m1 = ecos["m1"]
    m2_months = sorted(m2.keys())
    if len(m2_months) < 14:
        print("[ERROR] M2 시계열이 너무 짧습니다.", flush=True)
        sys.exit(1)

    latest_m2_ym = m2_months[-1]
    prev_m2_ym = shift_ym(latest_m2_ym, -1)
    yoy_base_ym = shift_ym(latest_m2_ym, -12)
    yoy_prev_base_ym = shift_ym(prev_m2_ym, -12)

    m2_val = m2[latest_m2_ym]
    m2_yoy = (m2_val / m2[yoy_base_ym] - 1.0) * 100.0 if yoy_base_ym in m2 else None
    m2_yoy_prev = (
        (m2[prev_m2_ym] / m2[yoy_prev_base_ym] - 1.0) * 100.0
        if (prev_m2_ym in m2 and yoy_prev_base_ym in m2)
        else None
    )
    m2_delta = f"{m2_yoy - m2_yoy_prev:+.2f}%p" if (m2_yoy is not None and m2_yoy_prev is not None) else None
    card_m2 = {
        "label": "한국 M2 YoY",
        "value": f"{m2_yoy:+.1f}%" if m2_yoy is not None else "-",
        "delta": m2_delta,
        "delta_color": "normal",
        "note": f"{latest_m2_ym[2:].replace('-', '.')} 평잔·계절 ({m2_val / 1000:,.0f}조)",
    }

    # ---------- 카드 2: M1 / M2 비율 ----------
    common_m = sorted(set(m1.keys()) & set(m2.keys()))
    latest_mm_ym = common_m[-1]
    prev_mm_ym = shift_ym(latest_mm_ym, -1)
    ratio_now = (m1[latest_mm_ym] / m2[latest_mm_ym]) * 100.0
    ratio_prev = (m1[prev_mm_ym] / m2[prev_mm_ym]) * 100.0 if prev_mm_ym in common_m else None
    card_m1m2 = {
        "label": "M1 / M2 비율",
        "value": f"{ratio_now:.1f}%",
        "delta": f"{ratio_now - ratio_prev:+.2f}%p" if ratio_prev is not None else None,
        "delta_color": "normal",
        "note": f"단기자금 비중 ({latest_mm_ym[2:].replace('-', '.')})",
    }

    # ---------- 카드 3: 국내 신용 스프레드 (회사채 AA- − 국고채 3Y) ----------
    aa_days = sorted(set(ecos["aa"].keys()) & set(ecos["ktb3"].keys()))
    if len(aa_days) < 2:
        print("[ERROR] 금리 스프레드 시계열이 부족합니다.", flush=True)
        sys.exit(1)
    d_now, d_prev = aa_days[-1], aa_days[-2]
    cs_now = ecos["aa"][d_now] - ecos["ktb3"][d_now]
    cs_prev = ecos["aa"][d_prev] - ecos["ktb3"][d_prev]
    card_spread = {
        "label": "신용 스프레드 (AA-)",
        "value": f"{cs_now:.2f}%p",
        "delta": f"{cs_now - cs_prev:+.2f}%p",
        "delta_color": "inverse",
        "note": f"회사채AA−국고3Y ({d_now[5:].replace('-', '.')})",
    }

    # 보조 금리 데이터 저장 (향후 탭 4 신호등용)
    def latest_val(d):
        if not d:
            return None, None
        k = sorted(d.keys())[-1]
        return k, d[k]

    term_days = sorted(set(ecos["ktb10"].keys()) & set(ecos["ktb3"].keys()))
    bbb_days = sorted(set(ecos["bbb"].keys()) & set(ecos["ktb3"].keys()))
    base_d, base_v = latest_val(ecos["base"])
    ktb3_d, ktb3_v = latest_val(ecos["ktb3"])
    ktb10_d, ktb10_v = latest_val(ecos["ktb10"])
    aa_d, aa_v = latest_val(ecos["aa"])
    bbb_d, bbb_v = latest_val(ecos["bbb"])
    extra_rates = {
        "date": d_now,
        "base_rate": round(base_v, 3) if base_v is not None else None,
        "ktb3y": round(ktb3_v, 3) if ktb3_v is not None else None,
        "ktb10y": round(ktb10_v, 3) if ktb10_v is not None else None,
        "corp_aa3y": round(aa_v, 3) if aa_v is not None else None,
        "corp_bbb3y": round(bbb_v, 3) if bbb_v is not None else None,
        "term_spread_10y_3y": (
            round(ecos["ktb10"][term_days[-1]] - ecos["ktb3"][term_days[-1]], 3) if term_days else None
        ),
        "policy_gap_3y": (
            round(ktb3_v - base_v, 3) if (ktb3_v is not None and base_v is not None) else None
        ),
        "credit_spread_bbb": (
            round(ecos["bbb"][bbb_days[-1]] - ecos["ktb3"][bbb_days[-1]], 3) if bbb_days else None
        ),
    }

    # ---------- 카드 4·5: 투자자예탁금 & 신용융자/예탁금 ----------
    dep_rows = fetch_naver_deposit()
    deposit_date = None
    if dep_rows:
        cur = dep_rows[0]
        prv = dep_rows[1] if len(dep_rows) > 1 else None
        deposit_date = cur["date"]
        mm_dd = deposit_date[5:].replace("-", ".")

        dep_jo = cur["dep_eok"] / 10000.0
        cred_jo = cur["cred_eok"] / 10000.0
        if cur["dep_diff_eok"] is not None:
            dep_diff_jo = cur["dep_diff_eok"] / 10000.0
        elif prv:
            dep_diff_jo = (cur["dep_eok"] - prv["dep_eok"]) / 10000.0
        else:
            dep_diff_jo = None

        lev_now = (cur["cred_eok"] / cur["dep_eok"]) * 100.0
        lev_prev = (prv["cred_eok"] / prv["dep_eok"]) * 100.0 if prv else None

        card_dep = {
            "label": "투자자예탁금",
            "value": f"{dep_jo:,.1f}조",
            "delta": f"{dep_diff_jo:+.2f}조" if dep_diff_jo is not None else None,
            "delta_color": "normal",
            "note": f"증시 대기자금 ({mm_dd})",
        }
        card_lev = {
            "label": "신용융자 / 예탁금",
            "value": f"{lev_now:.1f}%",
            "delta": f"{lev_now - lev_prev:+.2f}%p" if lev_prev is not None else None,
            "delta_color": "inverse",
            "note": f"신용잔고 {cred_jo:,.1f}조 ({mm_dd})",
        }
    else:
        print("[WARN] 네이버 증시자금동향 수집 실패 - 기존 값 유지 또는 대기 표시", flush=True)
        prev_cards = prev.get("cards") or []
        if len(prev_cards) >= 5 and prev_cards[3].get("value") not in (None, "-", "일시 지연"):
            card_dep = prev_cards[3]
            card_lev = prev_cards[4]
            deposit_date = (prev.get("meta") or {}).get("deposit_date")
        else:
            card_dep = {
                "label": "투자자예탁금",
                "value": "일시 지연",
                "delta": None,
                "delta_color": "off",
                "note": "API 응답 확인 필요",
            }
            card_lev = {
                "label": "신용융자 / 예탁금",
                "value": "일시 지연",
                "delta": None,
                "delta_color": "off",
                "note": "API 응답 확인 필요",
            }

    # ---------- 차트 1·2: 시가총액 / M2, 시가총액 / 명목 GDP (TTM) ----------
    mktcap_m2 = prev.get("mktcap_m2") or []
    mktcap_gdp = prev.get("mktcap_gdp") or []
    latest_mktcap_date = (prev.get("meta") or {}).get("mktcap_date")
    latest_mktcap_tril = (prev.get("meta") or {}).get("mktcap_tril")

    try:
        monthly_cap, latest_mktcap_date, latest_mktcap_tril = fetch_krx_monthly_mktcap(start_year=2015)
        gdp_ttm = ecos["gdp_ttm"]

        new_m2, new_gdp = [], []
        for ym in sorted(monthly_cap.keys()):
            if ym < "2016-01":
                continue
            dt_str, cap_bn = monthly_cap[ym]

            eligible_m2 = [k for k in m2_months if k <= ym]
            if eligible_m2:
                m2_ref_val = m2[eligible_m2[-1]]
                if m2_ref_val > 0:
                    new_m2.append({"date": dt_str, "value": round((cap_bn / m2_ref_val) * 100.0, 2)})

            eligible_gdp = [g for g in gdp_ttm if g[0] <= dt_str]
            if eligible_gdp:
                gdp_ref_val = eligible_gdp[-1][2]
                if gdp_ref_val > 0:
                    new_gdp.append({"date": dt_str, "value": round((cap_bn / gdp_ref_val) * 100.0, 2)})

        if new_m2 and new_gdp:
            mktcap_m2 = new_m2
            mktcap_gdp = new_gdp
            print(
                f"[OK] 비율 시계열 생성: 시총/M2 {len(new_m2)}개월(최신 {new_m2[-1]['value']}%), "
                f"시총/GDP {len(new_gdp)}개월(최신 {new_gdp[-1]['value']}%)",
                flush=True,
            )
    except Exception as e:
        print(f"[WARN] KRX 수집 실패(이전 시계열 유지): {e}", flush=True)
        if not mktcap_m2 or not mktcap_gdp:
            sys.exit(1)

    latest_gdp_q = ecos["gdp_ttm"][-1][1] if ecos["gdp_ttm"] else "-"
    out = {
        "updated_at": NOW_KST.strftime("%Y-%m-%d %H:%M KST"),
        "meta": {
            "m2_ref": latest_m2_ym,
            "gdp_ref": latest_gdp_q,
            "mktcap_date": latest_mktcap_date,
            "mktcap_tril": round(latest_mktcap_tril, 1) if latest_mktcap_tril is not None else None,
            "deposit_date": deposit_date,
        },
        "cards": [card_m2, card_m1m2, card_spread, card_dep, card_lev],
        "mktcap_m2": mktcap_m2,
        "mktcap_gdp": mktcap_gdp,
        "extra_rates": extra_rates,
    }

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(f"[DONE] {OUT_PATH} 저장 완료", flush=True)


if __name__ == "__main__":
    main()

import ast
import io
import json
import os
import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import requests

KST = timezone(timedelta(hours=9))
OUTPUT_PATH = "assets/dart_feed.json"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "*/*",
}
FALLBACK_WATCHLIST = {
    "삼성전자": "005930.KS",
    "경방": "000050.KS",
    "SK텔레콤": "017670.KS",
    "LS": "006260.KS",
    "셀트리온": "068270.KS",
    "현대위아": "011210.KS",
    "삼성전기": "009150.KS",
}


def mask_key(text, api_key):
    if not text:
        return ""
    return str(text).replace(api_key, "***") if api_key else str(text)


def load_watchlist_from_app():
    stocks = dict(FALLBACK_WATCHLIST)
    extra = []
    if not os.path.exists("app.py"):
        return stocks, extra
    try:
        with open("app.py", "r", encoding="utf-8") as f:
            tree = ast.parse(f.read())
        for node in tree.body:
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        if target.id == "WATCHLIST_STOCKS":
                            stocks = ast.literal_eval(node.value)
                        elif target.id == "EXTRA_DART_STOCKS":
                            extra = ast.literal_eval(node.value)
    except Exception as e:
        print(f"[WARN] app.py 파싱 실패, 기본 관심종목 사용: {e}")
    return stocks, extra


def fetch_corp_codes(api_key):
    url = "https://opendart.fss.or.kr/api/corpCode.xml"
    res = requests.get(url, params={"crtfc_key": api_key}, headers=HEADERS, timeout=(15, 60))
    content = res.content
    print(f"[INFO] corpCode HTTP={res.status_code}, bytes={len(content)}, url={mask_key(res.url, api_key)}")
    if res.status_code != 200 or not content.startswith(b"PK"):
        snippet = mask_key(content.decode("utf-8", errors="ignore")[:300], api_key)
        raise RuntimeError(f"corpCode.xml 수신 실패 (HTTP {res.status_code}): {snippet}")

    mapping = {}
    with zipfile.ZipFile(io.BytesIO(content)) as zf:
        xml_names = [n for n in zf.namelist() if n.lower().endswith(".xml")]
        if not xml_names:
            raise RuntimeError("고유번호 ZIP 내 XML 없음")
        with zf.open(xml_names[0]) as xf:
            root = ET.parse(xf).getroot()
            for item in root.findall("list"):
                sc = (item.findtext("stock_code") or "").strip()
                cc = (item.findtext("corp_code") or "").strip()
                cn = (item.findtext("corp_name") or "").strip()
                if len(sc) == 6 and sc.isdigit() and cc:
                    mapping[sc] = {"corp_code": cc, "corp_name": cn}
    print(f"[INFO] 고유번호 매핑 완료: {len(mapping)}개 상장사")
    return mapping


def fetch_market_top10(market="KOSPI"):
    url = f"https://m.stock.naver.com/api/stocks/marketValue/{market}?page=1&pageSize=15"
    out = []
    try:
        res = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
        if res.status_code == 200:
            for s in res.json().get("stocks") or []:
                code = str(s.get("itemCode", "")).strip()
                name = str(s.get("stockName", "")).strip()
                if len(code) == 6 and code.isdigit() and name:
                    out.append((name, code))
    except Exception as e:
        print(f"[WARN] {market} Top10 조회 실패: {e}")
    return out


def classify_disclosure(title):
    t = str(title or "")
    t_up = t.upper()
    if any(kw in t for kw in ("현금ㆍ현물배당", "현금·현물배당", "배당결정", "배당 결정", "주주명부폐쇄", "배당기준일")):
        return "dividend"
    if re.search(r"(?<![A-Za-z])IR(?![A-Za-z])", t_up) or any(
        kw in t for kw in ("기업설명회", "설명회", "잠정실적", "결산실적", "매출액또는손익구조", "실적")
    ):
        return "ir"
    if any(kw in t for kw in ("배당", "자기주식", "주주환원", "기업가치제고", "밸류업")):
        return "dividend"
    return None


def build_targets(corp_map, watchlist, extra):
    merged = {}

    def _add(name, stock_code, group_label):
        info = corp_map.get(stock_code)
        if not info:
            return False
        cc = info["corp_code"]
        if cc not in merged:
            merged[cc] = {
                "corp_code": cc,
                "name": name or info["corp_name"],
                "groups": [],
            }
        if group_label not in merged[cc]["groups"]:
            merged[cc]["groups"].append(group_label)
        return True

    for name, sym in watchlist.items():
        _add(name, str(sym).replace(".KS", "").replace(".KQ", ""), "관심종목")
    for name, code in extra:
        _add(name, str(code).strip(), "관심종목")

    top_notes = []
    for m_code, g_label in (("KOSPI", "코스피 Top10"), ("KOSDAQ", "코스닥 Top10")):
        raw_top = fetch_market_top10(m_code)
        if not raw_top:
            top_notes.append(f"{g_label} 자동 조회 실패")
            continue
        added = set()
        for name, code in raw_top:
            info = corp_map.get(code)
            if not info:
                continue
            cc = info["corp_code"]
            if cc in added:
                continue
            _add(name, code, g_label)
            added.add(cc)
            if len(added) >= 10:
                break
    return list(merged.values()), top_notes


def fetch_all_disclosures(api_key, targets, bgn_de, end_de):
    url = "https://opendart.fss.or.kr/api/list.json"

    def _fetch_one(t, p_ty):
        cc, nm, grps = t["corp_code"], t["name"], t["groups"]
        params = {
            "crtfc_key": api_key,
            "corp_code": cc,
            "bgn_de": bgn_de,
            "end_de": end_de,
            "pblntf_ty": p_ty,
            "page_count": 100,
        }
        try:
            res = requests.get(url, params=params, headers=HEADERS, timeout=(10, 20))
            if res.status_code != 200:
                return [], f"{nm}({p_ty}): HTTP {res.status_code}"
            data = res.json()
            status = str(data.get("status", ""))
            if status == "013":
                return [], None
            if status != "000":
                msg = mask_key(data.get("message", "응답 오류"), api_key)
                return [], f"{nm}({p_ty}): [{status}] {msg[:50]}"
            rows = []
            for item in data.get("list") or []:
                title = str(item.get("report_nm", "")).strip()
                cat = classify_disclosure(title)
                if not cat:
                    continue
                rcp_no = str(item.get("rcept_no", "")).strip()
                rcp_dt = str(item.get("rcept_dt", "")).strip()
                if not rcp_no or len(rcp_dt) != 8:
                    continue
                rows.append({
                    "rcept_no": rcp_no,
                    "rcept_dt": rcp_dt,
                    "corp_name": nm,
                    "groups": list(grps),
                    "cat": cat,
                    "title": title,
                    "url": f"https://dart.fss.or.kr/dsaf001/main.do?rcpNo={rcp_no}",
                    "p_ty": "거래소공시" if p_ty == "I" else "주요사항",
                })
            return rows, None
        except Exception as e:
            return [], f"{nm}({p_ty}): {mask_key(e, api_key)[:50]}"

    all_rows, errors, seen = [], [], set()
    with ThreadPoolExecutor(max_workers=5) as ex:
        futs = [ex.submit(_fetch_one, t, p_ty) for t in targets for p_ty in ("I", "B")]
        for fut in futs:
            rows, err = fut.result()
            if err:
                errors.append(err)
            for r in rows:
                if r["rcept_no"] not in seen:
                    seen.add(r["rcept_no"])
                    all_rows.append(r)

    all_rows.sort(key=lambda x: (x["rcept_dt"], x["rcept_no"]), reverse=True)
    return all_rows, errors


def main():
    api_key = os.environ.get("OPENDART_API_KEY", "").strip().strip('"').strip("'")
    if not api_key:
        print("[ERROR] OPENDART_API_KEY 환경변수가 비어 있습니다.")
        sys.exit(1)

    now_kst = datetime.now(KST)
    today_kst = now_kst.date()
    bgn_de = (today_kst - timedelta(days=90)).strftime("%Y%m%d")
    end_de = today_kst.strftime("%Y%m%d")

    watchlist, extra = load_watchlist_from_app()
    corp_map = fetch_corp_codes(api_key)
    targets, top_notes = build_targets(corp_map, watchlist, extra)
    if not targets:
        print("[ERROR] 조회 대상 기업 목록이 비어 있습니다.")
        sys.exit(1)

    rows, errors = fetch_all_disclosures(api_key, targets, bgn_de, end_de)
    if errors and len(errors) >= len(targets) * 2:
        print(f"[ERROR] 모든 공시 조회 실패 (샘플): {errors[:3]}")
        sys.exit(1)

    payload = {
        "updated_at": now_kst.strftime("%Y-%m-%d %H:%M KST"),
        "targets": targets,
        "top_notes": top_notes,
        "errors": errors,
        "rows": rows,
    }
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    print(f"[OK] {OUTPUT_PATH} 저장 완료 (기업 {len(targets)}개사, 공시 {len(rows)}건, 오류 {len(errors)}건)")


if __name__ == "__main__":
    main()

"""
우리동네 학교 소식 (키 필요 없음)
  - 학사일정: 나이스 교육정보 개방 포털 (open.neis.go.kr)
  - 공지사항·가정통신문: 각 학교 홈페이지 게시판 (최근 7일)
"""

import html
import re
import time
from datetime import datetime, timedelta

import requests

import config

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
SKIP_EVENTS = ("토요휴업일", "일요일", "공휴일", "성탄절", "신정", "설날", "추석", "대체", "삼일절",
               "어린이날", "부처님", "현충일", "광복절", "개천절", "한글날", "선거")


def _clean(t: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t or ""))).strip()


def schedule(today: datetime, days: int = 30) -> list[dict]:
    """앞으로 30일 학사일정 (여러 학교 같은 날 같은 행사는 하나로 묶음)."""
    frm, to = today.strftime("%Y%m%d"), (today + timedelta(days=days)).strftime("%Y%m%d")
    events: dict[tuple, list[str]] = {}
    for s in config.SCHOOLS:
        url = ("https://open.neis.go.kr/hub/SchoolSchedule?Type=json&pSize=200&ATPT_OFCDC_SC_CODE=B10"
               f"&SD_SCHUL_CODE={s['code']}&AA_FROM_YMD={frm}&AA_TO_YMD={to}")
        try:
            rows = requests.get(url, headers={"User-Agent": UA}, timeout=20).json()["SchoolSchedule"][1]["row"]
        except Exception:
            continue  # 일정이 없거나 잠깐 실패
        for r in rows:
            name = (r.get("EVENT_NM") or "").strip()
            if not name or any(k in name for k in SKIP_EVENTS):
                continue
            d = r["AA_YMD"]
            if name in ("여름방학", "겨울방학", "봄방학", "학년말방학") and \
                    any(n == name and s["name"] in v for (_, n), v in events.items()):
                continue  # 방학 기간은 첫날만
            events.setdefault((d, name), []).append(s["name"])
        time.sleep(0.5)
    out = []
    for (d, name), schools in sorted(events.items()):
        out.append({"date": f"{d[:4]}-{d[4:6]}-{d[6:]}", "event": name, "schools": schools})
    return out


def _board_links(home: str, page: str) -> dict[str, str]:
    """학교 홈페이지에서 '공지사항', '가정통신문' 게시판 주소 찾기."""
    found = {}
    for href, txt in re.findall(r'<a[^>]+href="(/\d+/subMenu\.do)"[^>]*>(.*?)</a>', page, re.S):
        t = _clean(txt)
        for key in ("가정통신문", "공지사항"):
            if t == key and key not in found:
                found[key] = home + href
    return found


def notices(today: datetime, days: int = 7) -> list[dict]:
    """각 학교 공지사항·가정통신문 중 최근 7일 글."""
    since = (today - timedelta(days=days)).strftime("%Y-%m-%d")
    out = []
    for s in config.SCHOOLS:
        sess = requests.Session()
        sess.headers["User-Agent"] = UA
        try:
            page = sess.get(s["home"], timeout=20).text
        except Exception:
            print(f"  ! {s['name']} 홈페이지 접속 실패")
            continue
        for board, url in _board_links(s["home"], page).items():
            try:
                sub = sess.get(url, timeout=20).text
                form = dict(re.findall(r'<input id="(\w+)" name="\w+" type="hidden" value="([^"]*)"', sub))
                if not form.get("bbsId"):
                    continue
                data = {"bbsId": form["bbsId"], "bbsTyCode": form.get("bbsTyCode", "dliv"),
                        "customRecordCountPerPage": "15", "pageIndex": "1"}
                lst = sess.post(s["home"] + "/dggb/module/board/selectBoardListAjax.do", data=data, timeout=20).text
            except Exception:
                continue
            for row in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", lst):
                title = re.search(r'class="samu"[^>]*>(.*?)</a>', row, re.S)
                date = re.search(r"<td>\s*(\d{4}-\d{2}-\d{2})\s*</td>", row)
                if not (title and date) or date.group(1) < since:
                    continue
                out.append({"school": s["name"], "board": board, "title": _clean(title.group(1)),
                            "date": date.group(1), "url": url})
            time.sleep(0.5)
    out.sort(key=lambda n: n["date"], reverse=True)
    return out


def collect_schools(today: datetime) -> dict:
    print("③ 우리동네 학교 소식 모으는 중...")
    sch = schedule(today)
    nts = notices(today)
    print(f"  - 학사일정 {len(sch)}건(30일), 공지·가정통신문 {len(nts)}건(7일)")
    return {"schedule": sch, "notices": nts}

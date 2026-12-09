"""
뉴스·유튜브 모으기 (키 필요 없음)
  - 구글 뉴스 RSS 검색 (최근 2일)
  - 유튜브 검색 결과 페이지에서 영상 정보 읽기
"""

import html
import json
import re
import time
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import timedelta, timezone
from email.utils import parsedate_to_datetime

import requests

import config

KST = timezone(timedelta(hours=9))
S = requests.Session()
S.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    "Accept-Language": "ko-KR,ko;q=0.9",
})


def _clean(t: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t or ""))).strip()


# ----------------------------------------------------------
# 구글 뉴스
# ----------------------------------------------------------
def fetch_google_news(query: str, days: int = 2) -> list[dict]:
    q = urllib.parse.quote(f"{query} when:{days}d")
    url = f"https://news.google.com/rss/search?q={q}&hl=ko&gl=KR&ceid=KR:ko"
    root = None
    for attempt in range(3):
        try:
            resp = S.get(url, timeout=15)
            if resp.status_code in (429, 503):  # 너무 빨리 요청하면 잠깐 막혀요 → 쉬었다 다시
                time.sleep(10 * (attempt + 1))
                continue
            resp.raise_for_status()
            root = ET.fromstring(resp.content)
            break
        except Exception as e:  # 연결이 잠깐 끊기면 쉬었다 다시
            if attempt == 2:
                print(f"  ! '{query}' 검색 실패: {type(e).__name__}")
                return []
            time.sleep(5 * (attempt + 1))
    time.sleep(1.5)
    if root is None:
        return []

    items = []
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        source = (it.findtext("source") or "").strip()
        if source and title.endswith(f" - {source}"):
            title = title[: -len(source) - 3].strip()
        try:
            published = parsedate_to_datetime(it.findtext("pubDate") or "").astimezone(KST)
        except Exception:
            published = None
        snippet = _clean(it.findtext("description"))
        if snippet.startswith(html.unescape(title)[:15]):
            snippet = ""  # 소개글이 제목 반복이면 버림
        items.append({
            "title": html.unescape(title),
            "url": (it.findtext("link") or "").strip(),  # 누르면 원문으로 넘어가는 구글 뉴스 주소
            "snippet": snippet[:300],
            "source": source,
            "published": published.strftime("%m/%d %H:%M") if published else "",
            "_ts": published.timestamp() if published else 0,
        })
    return items


def _norm(title: str) -> str:
    return re.sub(r"[^0-9a-z가-힣]", "", title.lower())[:30]


def _similar(a: str, b: str) -> bool:
    def grams(t: str) -> set[str]:
        t = re.sub(r"[^0-9a-z가-힣]", "", t.lower())
        return {t[i:i + 2] for i in range(len(t) - 1)}
    ga, gb = grams(a), grams(b)
    return bool(ga and gb) and len(ga & gb) / min(len(ga), len(gb)) > 0.4


def score_article(title: str, must: list[str]) -> int:
    if any(w in title for w in config.EXCLUDE_KEYWORDS) or not any(w in title for w in must):
        return 0
    score = 1 + sum(v for k, v in config.BONUS_KEYWORDS.items() if k in title)
    if any(r in title for r in config.OTHER_REGIONS) and not any(w in title for w in ("서울", "강서", "전국")):
        score -= 4
    return score


def collect_news(per_topic: int = 20) -> dict[str, list[dict]]:
    """분야별 후보 최대 20건 (AI에게 넘길 후보)."""
    print("① 뉴스 모으는 중...")
    seen: list[str] = []
    result = {}
    for topic, setting in config.NEWS_TOPICS.items():
        raw, keys = [], set()
        for q in setting["검색어"]:
            for a in fetch_google_news(q):
                k = _norm(a["title"])
                if k and k not in keys:
                    keys.add(k)
                    raw.append(a)
        for a in raw:
            a["score"] = score_article(a["title"], setting["꼭포함"])
        cands = sorted((a for a in raw if a["score"] > 0), key=lambda a: (a["score"], a["_ts"]), reverse=True)
        kept = []
        for a in cands:
            if any(_similar(a["title"], t) for t in seen):
                continue
            seen.append(a["title"])
            kept.append(a)
            if len(kept) >= per_topic:
                break
        result[topic] = kept
        print(f"  - {topic}: 검색 {len(raw)}건 → 후보 {len(kept)}건")
    return result


# ----------------------------------------------------------
# 유튜브
# ----------------------------------------------------------
def _text(node) -> str:
    if not node:
        return ""
    if "simpleText" in node:
        return node["simpleText"]
    return "".join(r.get("text", "") for r in node.get("runs", []))


def search_youtube(query: str, limit: int = 15) -> list[dict]:
    url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote(query)
    try:
        page = S.get(url, timeout=15, cookies={"CONSENT": "YES+1"}).text
    except Exception as e:
        print(f"  ! 유튜브 '{query}' 검색 실패: {e}")
        return []
    m = re.search(r"var ytInitialData = (\{.*?\});</script>", page, re.S)
    if not m:
        return []
    out = []

    def walk(o):
        if isinstance(o, dict):
            v = o.get("videoRenderer")
            if v and v.get("videoId"):
                out.append({
                    "id": v["videoId"],
                    "title": _text(v.get("title")),
                    "channel": _text(v.get("ownerText")),
                    "published": _text(v.get("publishedTimeText")),
                    "url": f"https://www.youtube.com/watch?v={v['videoId']}",
                })
                return
            for x in o.values():
                walk(x)
        elif isinstance(o, list):
            for x in o:
                walk(x)

    walk(json.loads(m.group(1)))
    time.sleep(1)
    return out[:limit]


def collect_youtube() -> dict:
    """일반 후보 + '이상한마케팅' 채널 후보(채널명 정확히 일치)를 따로 모아요."""
    print("② 유튜브 영상 모으는 중...")
    general, seen = [], set()
    for q in config.YOUTUBE_QUERIES:
        for v in search_youtube(q):
            if v["id"] not in seen and v["channel"] != config.MUST_CHANNEL:
                seen.add(v["id"])
                general.append(v)
    must, mseen = [], set()
    for q in config.MUST_CHANNEL_QUERIES:
        for v in search_youtube(q, limit=25):
            if v["channel"] == config.MUST_CHANNEL and v["id"] not in mseen:
                mseen.add(v["id"])
                must.append(v)
    print(f"  - 일반 후보 {len(general)}개, '{config.MUST_CHANNEL}' 후보 {len(must)}개")
    return {"general": general[:30], "must": must[:20]}

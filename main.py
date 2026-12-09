"""
씽킹랩 데일리 브리핑 - 메인 실행 파일

하는 일 (매일 아침 자동 실행):
  1) 구글 뉴스에서 분야별 최신 기사 모으기
  2) Claude AI로 "우리 교습소 입장" 요약 만들기
  3) 휴대폰용 대시보드 웹페이지(docs/index.html) 만들기
  4) 카카오톡 '나와의 채팅'으로 핵심 3가지 + [전문보기] 버튼 보내기

실행 방법:  python main.py
  - ANTHROPIC_API_KEY 가 없으면(기본): AI 없이 키워드로 기사를 고르고 tips.py의 팁을 붙여요. (무료)
  - ANTHROPIC_API_KEY 를 넣으면: Claude AI가 요약·해설을 써 줘요. (유료, 선택)
  - 카카오 키가 없으면: 카톡은 보내지 않고 보낼 내용만 화면에 보여줘요.
"""

import html
import json
import os
import re
import subprocess
import sys
import time
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

import requests

import config

KST = timezone(timedelta(hours=9))
ROOT = Path(__file__).parent
DOCS = ROOT / "docs"
ARCHIVE = DOCS / "archive"
TEMPLATE = ROOT / "templates" / "dashboard.html"

AI_MODEL = "claude-opus-5-5"


# ----------------------------------------------------------
# 1) 뉴스 모으기 (구글 뉴스 RSS - 무료, 키 필요 없음)
# ----------------------------------------------------------
def fetch_google_news(query: str, days: int = 3) -> list[dict]:
    q = urllib.parse.quote(f"{query} when:{days}d")
    url = f"https://news.google.com/rss/search?q={q}&hl=ko&gl=KR&ceid=KR:ko"
    root = None
    for attempt in range(3):
        try:
            resp = requests.get(url, timeout=15, headers={"User-Agent": "Mozilla/5.0 (briefing-bot)"})
            if resp.status_code in (429, 503):  # 너무 빨리 요청하면 잠깐 막혀요 → 쉬었다 다시
                time.sleep(10 * (attempt + 1))
                continue
            resp.raise_for_status()
            root = ET.fromstring(resp.content)
            break
        except Exception as e:  # 한 검색어가 실패해도 나머지는 계속
            print(f"  ! '{query}' 검색 실패: {e}")
            return []
    time.sleep(1.5)  # 구글에 예의 있게 천천히
    if root is None:
        print(f"  ! '{query}' 검색이 계속 막혀서 건너뛰어요")
        return []

    items = []
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        source = (it.findtext("source") or "").strip()
        # 구글 뉴스 제목 끝의 " - 언론사" 제거
        if source and title.endswith(f" - {source}"):
            title = title[: -len(source) - 3].strip()
        pub = it.findtext("pubDate") or ""
        try:
            published = parsedate_to_datetime(pub).astimezone(KST)
        except Exception:
            published = None
        items.append({
            "title": title,
            "link": (it.findtext("link") or "").strip(),
            "source": source,
            "published": published.strftime("%m/%d %H:%M") if published else "",
            "_ts": published.timestamp() if published else 0,
        })
    return items


def _norm(title: str) -> str:
    return re.sub(r"[^0-9a-z가-힣]", "", title.lower())[:30]


def _similar(a: str, b: str) -> bool:
    """두 기사 제목이 같은 사건을 다루는지 대략 판단 (두 글자 조각이 절반 넘게 겹치면 같은 기사로 봄)."""
    def grams(t: str) -> set[str]:
        t = re.sub(r"[^0-9a-z가-힣]", "", t.lower())
        return {t[i:i + 2] for i in range(len(t) - 1)}
    ga, gb = grams(a), grams(b)
    if not ga or not gb:
        return False
    return len(ga & gb) / min(len(ga), len(gb)) > 0.4


def score_article(title: str, must: list[str]) -> int:
    """기사 제목으로 '우리 교습소에 쓸모 있는 정도'를 점수로 매겨요. 0 이하면 빼요."""
    if any(w in title for w in config.EXCLUDE_KEYWORDS):
        return 0
    if not any(w in title for w in must):
        return 0
    score = 1 + sum(v for k, v in config.BONUS_KEYWORDS.items() if k in title)
    if any(r in title for r in config.OTHER_REGIONS) and not any(w in title for w in ("서울", "강서", "전국")):
        score -= 4
    return score


def collect_news() -> dict[str, list[dict]]:
    print("① 뉴스 모으는 중...")
    seen: set[str] = set()
    result: dict[str, list[dict]] = {}
    for topic, setting in config.NEWS_TOPICS.items():
        raw, raw_keys = [], set()
        for q in setting["검색어"]:
            for a in fetch_google_news(q):
                key = _norm(a["title"])
                if key and key not in raw_keys:
                    raw_keys.add(key)
                    raw.append(a)
        for a in raw:
            a["score"] = score_article(a["title"], setting["꼭포함"])
        # 점수 높은 순, 같으면 최신 순
        candidates = sorted((a for a in raw if a["score"] > 0),
                            key=lambda a: (a["score"], a["_ts"]), reverse=True)
        kept = []
        for a in candidates:
            # 같은 사건을 다룬 비슷한 기사는 하나만 (다른 분야에 이미 나온 것도 제외)
            if any(_similar(a["title"], t) for t in seen):
                continue
            seen.add(a["title"])
            kept.append(a)
            if len(kept) >= config.MAX_ARTICLES_PER_TOPIC:
                break
        result[topic] = kept
        print(f"  - {topic}: {len(raw)}건 중 {len(result[topic])}건 선택")
    return result


# ----------------------------------------------------------
# 2) AI 요약 (Claude)
# ----------------------------------------------------------
BRIEFING_SCHEMA = {
    "type": "object",
    "properties": {
        "top3": {
            "type": "array",
            "description": "오늘의 핵심 3가지. 정확히 3개.",
            "items": {
                "type": "object",
                "properties": {
                    "headline": {"type": "string", "description": "카톡에 들어갈 한 줄. 공백 포함 40자 이내."},
                    "detail": {"type": "string", "description": "대시보드용 2~3문장 설명과 원장님이 할 수 있는 행동"},
                },
                "required": ["headline", "detail"],
                "additionalProperties": False,
            },
        },
        "sections": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "topic": {"type": "string", "description": "입력으로 받은 분야 이름 그대로"},
                    "comment": {"type": "string", "description": "이 분야 오늘의 한 줄 총평"},
                    "items": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "id": {"type": "integer", "description": "입력 기사 번호"},
                                "summary": {"type": "string", "description": "기사 핵심 1문장"},
                                "why": {"type": "string", "description": "씽킹랩에 주는 의미 1문장"},
                            },
                            "required": ["id", "summary", "why"],
                            "additionalProperties": False,
                        },
                    },
                },
                "required": ["topic", "comment", "items"],
                "additionalProperties": False,
            },
        },
        "marketing_tip": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "body": {"type": "string", "description": "오늘 바로 해볼 수 있는 구체적 방법 3~5문장"},
                "example": {"type": "string", "description": "그대로 복사해 쓸 수 있는 블로그/릴스/문자 문구 예시"},
            },
            "required": ["title", "body", "example"],
            "additionalProperties": False,
        },
        "today_todo": {"type": "string", "description": "오늘 10분 안에 할 수 있는 일 1가지"},
    },
    "required": ["top3", "sections", "marketing_tip", "today_todo"],
    "additionalProperties": False,
}

SYSTEM_PROMPT = f"""당신은 서울 강서구의 1인 초등 과학교습소 원장님을 돕는 아침 브리핑 비서입니다.
원장님은 바쁜 자영업자이고 코딩·마케팅 전문가가 아닙니다. 쉬운 말로, 짧고 실용적으로 씁니다.

[가게 정보]
{config.SHOP_PROFILE}

[작성 원칙]
- 기사 내용에 없는 사실·숫자를 지어내지 않습니다. 기사 제목만 보고 확실하지 않으면 "~로 보입니다"처럼 씁니다.
- 각 분야에서 원장님께 쓸모 있는 기사만 고릅니다(분야당 최대 4개). 관련 없는 기사는 빼고, 쓸 만한 기사가 없으면 items를 비우고 comment에 "오늘은 눈에 띄는 소식이 없어요"라고 씁니다.
- top3는 오늘 원장님이 꼭 알아야 할 것 3가지입니다. 뉴스 2개 + 마케팅 팁 1개처럼 섞어도 됩니다.
- top3 headline은 카톡 미리보기에 들어가니 공백 포함 40자 이내로 씁니다. 이모지는 맨 앞에 1개만.
- 마케팅 팁은 네이버 플레이스·블로그·예약, 인스타 릴스, 학부모 후기 모으기 등 1인 교습소가 오늘 바로 할 수 있는 것으로 씁니다.
- 학부모 대상 문구는 과장 광고·최상급 표현("최고", "1등")과 다른 학원 비방을 피합니다.
"""


def build_ai_input(news: dict[str, list[dict]]) -> tuple[str, dict[int, dict]]:
    lookup: dict[int, dict] = {}
    lines = []
    n = 0
    for topic, articles in news.items():
        lines.append(f"\n## 분야: {topic}")
        if not articles:
            lines.append("(기사 없음)")
        for a in articles:
            n += 1
            lookup[n] = a
            lines.append(f"[{n}] {a['title']} ({a['source']}, {a['published']})")
    return "\n".join(lines), lookup


def summarize_with_ai(news: dict[str, list[dict]], today: str) -> dict:
    import anthropic

    print("② AI 요약 중... (30초~2분 걸릴 수 있어요)")
    articles_text, lookup = build_ai_input(news)
    client = anthropic.Anthropic()
    response = client.beta.messages.create(
        model=AI_MODEL,
        max_tokens=16000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",  # 드물게 AI가 거절하면 다른 모델이 대신 처리
        system=SYSTEM_PROMPT,
        output_config={
            "effort": "medium",
            "format": {"type": "json_schema", "schema": BRIEFING_SCHEMA},
        },
        messages=[{
            "role": "user",
            "content": f"오늘은 {today}입니다. 아래 기사 목록으로 오늘의 브리핑을 만들어 주세요.\n{articles_text}",
        }],
    )
    if response.stop_reason in ("refusal", "max_tokens"):
        raise RuntimeError(f"AI 응답이 완성되지 않았어요 (stop_reason={response.stop_reason})")
    text = "".join(b.text for b in response.content if b.type == "text")
    data = json.loads(text)

    # 기사 번호 → 실제 기사 정보(제목, 링크) 연결
    for sec in data["sections"]:
        linked = []
        for item in sec["items"]:
            a = lookup.get(item["id"])
            if a:
                linked.append({**item, "title": a["title"], "link": a["link"],
                               "source": a["source"], "published": a["published"]})
        sec["items"] = linked
    data["ai"] = True
    return data


TOPIC_EMOJI = {"지역 상권": "🏘️", "업종 트렌드": "🔬", "교육 정책": "🏫",
               "원가·운영비": "💸", "정책·지원금": "💰", "플랫폼·마케팅": "📱"}


def _short(text: str, n: int = 34) -> str:
    return text if len(text) <= n else text[: n - 1].rstrip(" .…·,") + "…"


def summarize_without_ai(news: dict[str, list[dict]], now: datetime) -> dict:
    """AI 없이 만드는 무료 브리핑: 키워드로 고른 기사 + 씽킹랩 맞춤 팁."""
    import tips

    print("② 키워드로 기사를 고르고 오늘의 팁을 붙이는 중...")
    sections = []
    for topic, articles in news.items():
        why = config.NEWS_TOPICS[topic]["의미"]
        items = [{**a, "summary": "", "why": why} for a in articles]
        comment = "" if items else "오늘은 눈에 띄는 소식이 없어요."
        sections.append({"topic": topic, "comment": comment, "items": items})

    # 오늘의 팁 (날짜마다 순서대로 바뀌어요)
    tip = tips.TIPS[now.timetuple().tm_yday % len(tips.TIPS)]

    # 핵심 3가지 = 점수 높은 뉴스 2개(서로 다른 분야) + 오늘의 팁
    best = sorted(((a["score"], a["_ts"], topic, a) for topic, arts in news.items() for a in arts),
                  key=lambda x: (x[0], x[1]), reverse=True)
    top3, used_topics = [], set()
    for _, _, topic, a in best:
        if topic in used_topics:
            continue
        used_topics.add(topic)
        top3.append({"headline": f"{TOPIC_EMOJI.get(topic, '📰')} {_short(a['title'])}",
                     "detail": f"[{topic}] {config.NEWS_TOPICS[topic]['의미']}"})
        if len(top3) == 2:
            break
    top3.append({"headline": f"💡 {tip['title']}", "detail": tip["body"]})
    while len(top3) < 3:
        top3.insert(0, {"headline": "📭 오늘은 눈에 띄는 뉴스가 적어요", "detail": ""})

    return {
        "top3": top3[:3],
        "sections": sections,
        "marketing_tip": {"title": tip["title"], "body": tip["body"], "example": tip["example"]},
        "today_todo": tip["todo"],
        "month_focus": tips.MONTH_FOCUS.get(now.month, ""),
        "ai": False,
    }


# ----------------------------------------------------------
# 3) 대시보드 웹페이지 만들기
# ----------------------------------------------------------
def render_dashboard(briefing: dict, date_str: str) -> None:
    print("③ 대시보드 만드는 중...")
    ARCHIVE.mkdir(parents=True, exist_ok=True)
    (DOCS / ".nojekyll").touch()

    # 지난 브리핑 목록 (최근 30일)
    past = sorted((p.stem for p in ARCHIVE.glob("*.html")), reverse=True)
    past = [d for d in past if d != date_str][:30]

    payload = {
        "name": config.BRIEFING_NAME,
        "date": date_str,
        "generated": datetime.now(KST).strftime("%Y-%m-%d %H:%M"),
        "briefing": briefing,
        "archive": past,
    }
    # </script> 같은 문자열이 데이터 안에 있어도 안전하도록 처리
    data_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    template = TEMPLATE.read_text(encoding="utf-8")
    page = template.replace("__BRIEFING_TITLE__", html.escape(config.BRIEFING_NAME))

    (DOCS / "index.html").write_text(
        page.replace("__BRIEFING_DATA__", data_json).replace("__BASE__", ""), encoding="utf-8")
    (ARCHIVE / f"{date_str}.html").write_text(
        page.replace("__BRIEFING_DATA__", data_json).replace("__BASE__", "../"), encoding="utf-8")


# ----------------------------------------------------------
# 4) 카카오톡 '나에게 보내기'
# ----------------------------------------------------------
TOKEN_FILE = ROOT / "kakao_refresh.enc"


def _token_cipher():
    """카카오 토큰을 암호화할 열쇠. GitHub 비밀값(클라이언트 시크릿)으로 만들어서 공개 저장소에 올려도 안전해요."""
    import base64
    import hashlib
    from cryptography.fernet import Fernet

    secret = os.environ.get("KAKAO_CLIENT_SECRET", "")
    if not secret:
        return None
    key = base64.urlsafe_b64encode(hashlib.sha256(("thinkinglab-briefing:" + secret).encode()).digest())
    return Fernet(key)


def load_refresh_token() -> str:
    cipher = _token_cipher()
    if cipher and TOKEN_FILE.exists():
        try:
            return cipher.decrypt(TOKEN_FILE.read_bytes()).decode()
        except Exception:
            print("  ! 저장된 카카오 토큰을 읽지 못해 GitHub 비밀값의 토큰을 써요.")
    return os.environ["KAKAO_REFRESH_TOKEN"]


def kakao_refresh_access_token() -> str:
    rest_key = os.environ["KAKAO_REST_API_KEY"]
    refresh_token = load_refresh_token()
    data = {"grant_type": "refresh_token", "client_id": rest_key, "refresh_token": refresh_token}
    if os.environ.get("KAKAO_CLIENT_SECRET"):
        data["client_secret"] = os.environ["KAKAO_CLIENT_SECRET"]
    resp = requests.post("https://kauth.kakao.com/oauth/token", data=data, timeout=15)
    if resp.status_code != 200:
        raise RuntimeError(f"카카오 토큰 갱신 실패: {resp.text}")
    tok = resp.json()

    # 리프레시 토큰은 약 2달마다 새로 발급돼요. 새 토큰이 오면 암호화해서 저장소에 자동 저장.
    new_refresh = tok.get("refresh_token")
    if new_refresh and new_refresh != refresh_token:
        save_new_refresh_token(new_refresh)
    return tok["access_token"]


def save_new_refresh_token(token: str) -> None:
    cipher = _token_cipher()
    if os.environ.get("GITHUB_ACTIONS") and cipher:
        TOKEN_FILE.write_bytes(cipher.encrypt(token.encode()))
        print("  - 새 카카오 토큰을 암호화해서 저장했어요. (자동 갱신)")
    elif os.environ.get("GITHUB_ACTIONS"):
        print("  ! KAKAO_CLIENT_SECRET이 없어 새 토큰을 저장하지 못했어요. 두 달 안에 kakao_setup.py를 다시 해주세요.")
    else:
        local = ROOT / "kakao_token.json"
        info = json.loads(local.read_text(encoding="utf-8")) if local.exists() else {}
        info["refresh_token"] = token
        local.write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
        print("  - 새 카카오 리프레시 토큰을 kakao_token.json에 저장했어요.")


def build_kakao_text(briefing: dict, date_str: str) -> str:
    d = datetime.strptime(date_str, "%Y-%m-%d")
    weekday = "월화수목금토일"[d.weekday()]
    header = f"☀️ {config.BRIEFING_NAME}\n{d.month}/{d.day}({weekday}) 오늘의 핵심 3가지\n"
    lines = [f"{i}. {t['headline']}" for i, t in enumerate(briefing["top3"][:3], 1)]
    text = header + "\n" + "\n".join(lines)
    # 카카오 텍스트 메시지는 최대 200자
    if len(text) > 200:
        budget = (200 - len(header) - 2) // 3 - 4
        lines = [f"{i}. {t['headline'][:budget]}…" if len(t["headline"]) > budget
                 else f"{i}. {t['headline']}" for i, t in enumerate(briefing["top3"][:3], 1)]
        text = (header + "\n" + "\n".join(lines))[:200]
    return text


def send_kakao(briefing: dict, date_str: str, page_url: str) -> None:
    text = build_kakao_text(briefing, date_str)
    if not (os.environ.get("KAKAO_REST_API_KEY") and os.environ.get("KAKAO_REFRESH_TOKEN")):
        print("④ (시험 모드) 카카오 키가 없어 카톡은 보내지 않아요. 보낼 내용:\n")
        print(text)
        print(f"\n   [전문보기] → {page_url}")
        return

    print("④ 카카오톡 보내는 중...")
    access_token = kakao_refresh_access_token()
    template = {
        "object_type": "text",
        "text": text,
        "link": {"web_url": page_url, "mobile_web_url": page_url},
        "button_title": "전문보기",
    }
    resp = requests.post(
        "https://kapi.kakao.com/v2/api/talk/memo/default/send",
        headers={"Authorization": f"Bearer {access_token}"},
        data={"template_object": json.dumps(template, ensure_ascii=False)},
        timeout=15,
    )
    if resp.status_code != 200 or resp.json().get("result_code") != 0:
        raise RuntimeError(f"카카오톡 전송 실패: {resp.text}")
    print("  - 카톡 전송 완료!")


# ----------------------------------------------------------
def main() -> None:
    now = datetime.now(KST)
    date_str = now.strftime("%Y-%m-%d")
    base_url = os.environ.get("DASHBOARD_URL", "").rstrip("/")
    # 날짜가 들어간 주소를 보내야 카톡 미리보기·캐시가 꼬이지 않아요
    page_url = f"{base_url}/archive/{date_str}.html" if base_url else str((ARCHIVE / f"{date_str}.html").resolve())

    news = collect_news()
    if os.environ.get("ANTHROPIC_API_KEY"):
        briefing = summarize_with_ai(news, now.strftime("%Y년 %m월 %d일"))
    else:
        briefing = summarize_without_ai(news, now)

    render_dashboard(briefing, date_str)
    send_kakao(briefing, date_str, page_url)
    print("\n✅ 완료!")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"\n❌ 오류가 났어요: {e}")
        sys.exit(1)

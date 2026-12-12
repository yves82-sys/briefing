"""
씽킹랩 데일리 브리핑 - 전체 실행 (매일 아침 GitHub Actions가 실행)
  ① 뉴스 모으기 ② 유튜브 모으기 ③ AI 요약(Claude 구독) ④ 저장(Upstash) ⑤ 카톡 발송

내 컴퓨터에서 시험: python main.py        (카톡까지 보냄)
                    python main.py --no-kakao
"""

import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import collect
import config
import kakao
import lessons
import schools
import store
import summarize

KST = timezone(timedelta(hours=9))
ROOT = Path(__file__).parent
TOPIC_EMOJI = {"교육지원청": "🏛", "주변 과학교육": "🧪", "지역 상권": "📍", "업종 트렌드": "🔬", "원가": "🧾", "정책·지원금": "💰",
               "플랫폼": "📱", "마케팅": "📣", "업계 동향": "🏫"}


def load_local_env():
    """내 컴퓨터에서 실행할 때: 비밀값.env, web/.env.local 의 값을 읽어요 (화면에 출력 안 함)."""
    for f in (ROOT / "비밀값.env", ROOT / "web" / ".env.local"):
        if f.exists():
            for line in f.read_text(encoding="utf-8-sig").splitlines():
                if "=" in line and not line.strip().startswith("#"):
                    k, v = line.split("=", 1)
                    v = v.strip().strip('"')
                    if v and not os.environ.get(k.strip()):
                        os.environ[k.strip()] = v


def pick_supports(ai: dict, supports: list[dict], today: str) -> list[dict]:
    """AI가 고른 공고만, 마감 임박한 순서로."""
    pool = {s["id"]: s for s in supports}
    t = datetime.strptime(today, "%Y-%m-%d")
    out = []
    for x in ai.get("supports", []):
        s = pool.get(x["id"])
        if not s or s["id"] in [o["id"] for o in out]:
            continue
        dday = (datetime.strptime(s["end"], "%Y-%m-%d") - t).days if s["end"] else None
        out.append({**s, "reason": x["reason"], "dday": dday})
    return sorted(out, key=lambda s: (s["dday"] is None, s["dday"] if s["dday"] is not None else 0))


def assemble(ai: dict, news: dict, yt: dict, today: str, issues: list[str], supports: list[dict],
             lesson: dict) -> dict:
    sections = []
    for topic in config.NEWS_TOPICS:
        sec = next((s for s in ai["sections"] if s["topic"] == topic), {"articles": []})
        arts = []
        for x in sec["articles"]:
            try:
                t, i = x["id"].split("|")
                a = news[t][int(i)]
            except Exception:
                issues.append(f"AI가 없는 기사 id를 골라서 뺐어요: {x.get('id')}")
                continue
            arts.append({"title": a["title"], "source": a["source"], "published": a["published"],
                         "url": a["url"], "summary": x["summary"], "points": x["points"],
                         "impact": x["impact"], "todo": x["todo"]})
        sections.append({"topic": topic, "emoji": TOPIC_EMOJI.get(topic, "📰"), "articles": arts})

    # 영상: 실제 검색된 것만, '이상한마케팅' 최소 1개 보장
    pool = {v["id"]: v for v in yt["must"] + yt["general"]}
    videos = []
    for x in ai["videos"]:
        v = pool.get(x["id"])
        if v and v["id"] not in [y["id"] for y in videos]:
            videos.append({**v, "reason": x["reason"]})
    if not any(v["channel"] == config.MUST_CHANNEL for v in videos):
        if yt["must"]:
            v = yt["must"][0]
            videos = [{**v, "reason": f"{config.MUST_CHANNEL} 채널의 최근 영상이에요."}] + videos[:2]
        else:
            issues.append(f"오늘은 '{config.MUST_CHANNEL}' 채널 영상이 검색되지 않았어요.")

    lesson_pool = {v["id"]: v for v in lesson["videos"]}
    refs = [{**lesson_pool[x["id"]], "point": x["point"]} for x in ai.get("lesson_refs", []) if x["id"] in lesson_pool]
    trend = {**{v["id"]: v for v in yt.get("trend", [])}, **lesson_pool}
    ideas = []
    for x in ai.get("reels_ideas", []):
        ref = trend.get(x.get("ref_id", ""))
        ideas.append({**x, "ref": {"title": ref["title"], "url": ref["url"], "channel": ref["channel"]} if ref else None})

    return {
        "date": today,
        "title": config.BRIEFING_NAME,
        "top3": ai["top3"],
        "summary": ai["summary"],
        "lessons": {**lessons.public_view(lesson), "refs": refs, "insta_words": ai.get("insta_words", [])},
        "sections": sections,
        "supports": pick_supports(ai, supports, today),
        "marketing": {"tip": ai["tip"], "reels_ideas": ideas, "videos": videos[:3],
                      "channels": config.CHANNELS, "tools": config.TOOLS},
        "issues": issues,
    }


def wait_until_send_time():
    """GitHub 예약 실행일 때: 7시 30분(한국시간)까지 기다렸다가 보내요. 이미 지났으면 바로."""
    if os.environ.get("GITHUB_EVENT_NAME") != "schedule":
        return
    hh, mm = config.SEND_TIME
    now = datetime.now(KST)
    target = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
    wait = (target - now).total_seconds()
    if 0 < wait < 3600:
        print(f"  - {hh}시 {mm:02d}분까지 {int(wait // 60)}분 기다렸다 보내요")
        time.sleep(wait)


def clean_env():
    """비밀값 앞뒤의 공백·보이지 않는 글자(BOM) 제거."""
    for k in ("KV_REST_API_URL", "KV_REST_API_TOKEN", "KAKAO_REST_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN", "DASHBOARD_URL"):
        if os.environ.get(k):
            os.environ[k] = os.environ[k].strip().lstrip("﻿").strip()


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    load_local_env()
    clean_env()
    now = datetime.now(KST)
    today = now.strftime("%Y-%m-%d")
    issues: list[str] = []

    news = collect.collect_news()
    yt = collect.collect_youtube()
    supports = collect.collect_supports(today)
    try:
        school = schools.collect_schools(now.replace(tzinfo=None))
    except Exception as e:
        school = {"schedule": [], "notices": []}
        issues.append(f"학교 소식을 가져오지 못했어요: {type(e).__name__}")

    try:
        lesson = lessons.collect_lessons(today)
    except Exception as e:
        lesson = {"current": None, "next": None, "videos": []}
        issues.append(f"수업계획안을 읽지 못했어요: {type(e).__name__}")
    if not lesson["next"]:
        issues.append("다음 수업계획안이 없어요. 새 달 계획안을 넣어 주세요.")

    recent = [r for r in store.recent_videos() if r["date"] >= (now - timedelta(days=7)).strftime("%Y-%m-%d")] \
        if store.enabled() else []
    try:
        past = [(now - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(1, 8)]
        recent_reels = store.recent_reels(past) if store.enabled() else []
    except Exception as e:
        recent_reels = []
        issues.append(f"지난 릴스 아이디어를 읽지 못해 소재가 겹칠 수 있어요: {type(e).__name__}")
    print("④ AI 요약 중... (몇 분 걸려요)")
    ai = summarize.run_claude(summarize.build_prompt(news, yt, [r["id"] for r in recent], today, supports, school, recent_reels, lesson))
    b = assemble(ai, news, yt, today, issues, supports, lesson)
    b["schools"] = {**school, "brief": ai.get("school_brief", []), "names": [s["name"] for s in config.SCHOOLS]}
    b["front_topics"] = config.FRONT_TOPICS
    b["marketing_todo"] = ai.get("marketing_todo", [])

    (ROOT / "last_briefing.json").write_text(json.dumps(b, ensure_ascii=False, indent=2), encoding="utf-8")
    if store.enabled():
        store.save_briefing(b)
        try:  # 실패해도 카톡은 보내도록
            store.save_recent_videos(recent + [{"id": v["id"], "date": today} for v in b["marketing"]["videos"]])
        except Exception as e:
            print(f"  ! 최근 추천 영상 기록 실패(다음에 같은 영상이 나올 수 있어요): {type(e).__name__}")
        print("⑤ 저장 완료 (Upstash)")
    else:
        print("⑤ 저장소 연결 전이라 last_briefing.json 파일로만 저장했어요")

    base = os.environ.get("DASHBOARD_URL", "").rstrip("/")
    if "--no-kakao" in sys.argv or not (base and os.environ.get("KAKAO_REST_API_KEY")):
        print("⑥ 카톡은 건너뛰었어요")
    else:
        wait_until_send_time()
        d = now
        title = f"☀️ {config.BRIEFING_NAME} {d.month}/{d.day}({'월화수목금토일'[d.weekday()]})"
        kakao.send_briefing(title, b["top3"], b["marketing"]["reels_ideas"], f"{base}/d/{today}")
    if issues:
        print("문제 목록:", *issues, sep="\n  - ")


if __name__ == "__main__":
    main()

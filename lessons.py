"""수업계획안: 이번 주·다음 수업을 찾고, 수업 주제에 맞는 레퍼런스 영상을 모아요.

새 달 계획안 넣기: 수업계획/2027-01.json 을 만들고  python lessons.py 2027-01
  (계획안은 비공개 저장소 Upstash에만 저장되고 GitHub에는 올라가지 않아요)
"""

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import collect
import store

FOLDER = Path(__file__).parent / "수업계획"


def _load_month(month: str) -> list[dict]:
    if store.enabled():
        v = store.get(f"lessons:{month}")
        return json.loads(v) if v else []
    f = FOLDER / f"{month}.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else []


def find_weeks(today: str) -> dict:
    """{current: 이번 주 수업 또는 None, next: 다음 수업 또는 None}"""
    t = datetime.strptime(today, "%Y-%m-%d")
    months = sorted({(t + timedelta(days=d)).strftime("%Y-%m") for d in (-7, 0, 28)})
    weeks = sorted((w for m in months for w in _load_month(m)), key=lambda w: w["start"])
    return {"current": next((w for w in weeks if w["start"] <= today <= w["end"]), None),
            "next": next((w for w in weeks if w["start"] > today), None)}


def collect_lessons(today: str, per_lesson: int = 8) -> dict:
    """수업별 레퍼런스 후보 영상. 제목에 수업 관련 낱말이 있는 것만, 조회수 높은 순."""
    print("③ 수업 주제 레퍼런스 영상 모으는 중...")
    weeks = find_weeks(today)
    videos, seen = [], set()
    for when in ("current", "next"):
        for le in (weeks[when] or {}).get("lessons", []):
            found = []
            for q in le["queries"]:
                for v in collect.search_youtube(q, limit=15, shorts=True):
                    if v["id"] not in seen and any(k.lower() in v["title"].lower() for k in le["match"]):
                        seen.add(v["id"])
                        found.append({**v, "lesson": le["title"]})
            found.sort(key=lambda v: collect._views(v["views"]), reverse=True)
            print(f"  - {le['title']}: {len(found)}개")
            videos += found[:per_lesson]
    return {**weeks, "videos": videos}


def public_view(weeks: dict) -> dict:
    """대시보드에 보여줄 내용만 (날짜·학년·주제)."""
    def view(w):
        return w and {"start": w["start"], "end": w["end"],
                      "lessons": [{k: le[k] for k in ("grade", "title")} for le in w["lessons"]]}
    return {"current": view(weeks["current"]), "next": view(weeks["next"])}


if __name__ == "__main__":
    import main
    sys.stdout.reconfigure(encoding="utf-8")
    main.load_local_env()
    main.clean_env()
    month = sys.argv[1]
    plan = json.loads((FOLDER / f"{month}.json").read_text(encoding="utf-8"))
    store.set(f"lessons:{month}", json.dumps(plan, ensure_ascii=False))
    print(f"{month} 계획안 저장 완료: {len(plan)}주")

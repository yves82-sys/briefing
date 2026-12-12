"""
AI 요약: 원장님의 Claude 구독으로 `claude -p` 실행 (API 키 요금 없음)
"""

import glob
import json
import os
import shutil
import subprocess

import config

SCHEMA = {
    "type": "object",
    "properties": {
        "top3": {
            "type": "array", "minItems": 3, "maxItems": 3,
            "items": {"type": "object", "properties": {
                "headline": {"type": "string", "description": "카톡용 한 줄, 공백 포함 35자 이내"},
                "topic": {"type": "string"},
            }, "required": ["headline", "topic"]},
        },
        "summary": {"type": "array", "minItems": 3, "maxItems": 3, "items": {"type": "string"},
                    "description": "오늘의 3줄 요약. 원장님 입장에서 한 문장씩"},
        "sections": {
            "type": "array",
            "items": {"type": "object", "properties": {
                "topic": {"type": "string"},
                "articles": {"type": "array", "maxItems": 3, "items": {"type": "object", "properties": {
                    "id": {"type": "string", "description": "후보 기사 id 그대로"},
                    "summary": {"type": "string", "description": "4~6문장 상세 요약. 입력에 있는 사실만"},
                    "points": {"type": "array", "items": {"type": "string"}, "maxItems": 3},
                    "impact": {"type": "string", "description": "씽킹랩에 미치는 영향, 구체적으로"},
                    "todo": {"type": "string", "description": "오늘 원장님이 해볼 수 있는 일 1가지"},
                }, "required": ["id", "summary", "points", "impact", "todo"]}},
            }, "required": ["topic", "articles"]},
        },
        "tip": {"type": "object", "properties": {
            "title": {"type": "string"},
            "why": {"type": "string"},
            "steps": {"type": "array", "minItems": 3, "maxItems": 5, "items": {"type": "string"}},
        }, "required": ["title", "why", "steps"]},
        "marketing_todo": {
            "type": "array", "minItems": 3, "maxItems": 3,
            "description": "원장님이 오늘 직접 해야 할 마케팅 3가지. 합쳐서 30분 안에 끝나게",
            "items": {"type": "object", "properties": {
                "task": {"type": "string", "description": "할 일 한 줄"},
                "channel": {"type": "string", "description": "네이버 블로그/플레이스/인스타/카카오톡 채널/학부모 카톡 등"},
                "how": {"type": "string", "description": "바로 따라 할 수 있게 구체적으로 (예시 문구 포함)"},
                "minutes": {"type": "integer", "description": "예상 소요 시간(분)"},
                "why": {"type": "string", "description": "오늘 이걸 하는 이유 (오늘 학교 일정·뉴스·시기 근거)"},
            }, "required": ["task", "channel", "how", "minutes", "why"]},
        },
        "school_brief": {
            "type": "array", "minItems": 1, "maxItems": 4,
            "description": "우리동네 학교 학사일정·가정통신문에서 교습소가 알아야 할 점과 할 일. 입력에 있는 일정·제목만 근거로",
            "items": {"type": "string"},
        },
        "lesson_refs": {
            "type": "array", "maxItems": 5,
            "description": "수업 주제 레퍼런스 후보 영상 중 릴스 찍을 때 참고할 것 3~5개. 후보가 없으면 빈 배열",
            "items": {"type": "object", "properties": {
                "id": {"type": "string", "description": "후보 영상 id 그대로"},
                "point": {"type": "string", "description": "어느 수업에 어떻게 참고하면 좋은지 한 문장. 영상 내용은 모르니 제목에서 알 수 있는 것만"},
            }, "required": ["id", "point"]},
        },
        "insta_words": {
            "type": "array", "maxItems": 6,
            "description": "인스타에서 직접 찾아볼 검색어·해시태그 (수업 주제 관련). 수업 정보가 없으면 빈 배열",
            "items": {"type": "string"},
        },
        "reels_ideas": {
            "type": "array", "minItems": 3, "maxItems": 3,
            "description": "요즘 뜨는 과학실험 영상을 참고해 씽킹랩 수업에서 찍을 수 있는 릴스 아이디어",
            "items": {"type": "object", "properties": {
                "title": {"type": "string"},
                "hook": {"type": "string", "description": "첫 3초 자막/장면"},
                "how": {"type": "string", "description": "어떤 실험이고 왜 눈길을 끄는지, 준비물과 주의점 2~3문장"},
                "shots": {"type": "array", "items": {"type": "string"}, "minItems": 3, "maxItems": 5,
                          "description": "찍는 장면 순서 (손·현미경 화면 위주, 아이 얼굴 없이)"},
                "caption": {"type": "string", "description": "올릴 때 그대로 복사해 쓸 글"},
                "hashtags": {"type": "array", "items": {"type": "string"}, "maxItems": 8},
                "class_link": {"type": "string", "description": "어떤 수업과 연결되는지. 수업계획안에 있으면 날짜·학년·수업 이름"},
                "ref_id": {"type": "string", "description": "참고한 뜨는 영상 id. 없으면 빈 문자열"},
            }, "required": ["title", "hook", "how", "shots", "caption", "hashtags", "class_link", "ref_id"]},
        },
        "supports": {
            "type": "array", "maxItems": 8,
            "description": "후보 공고 중 이 교습소(서울 강서구 소상공인, 교육서비스업, 1인 운영)가 실제로 신청할 만한 것만",
            "items": {"type": "object", "properties": {
                "id": {"type": "string"},
                "reason": {"type": "string", "description": "왜 해당되는지 한 문장. 공고 제목에 근거"},
            }, "required": ["id", "reason"]},
        },
        "videos": {
            "type": "array", "minItems": 1, "maxItems": 3,
            "items": {"type": "object", "properties": {
                "id": {"type": "string", "description": "후보 영상 id 그대로"},
                "reason": {"type": "string", "description": "원장님께 추천하는 이유 한 문장"},
            }, "required": ["id", "reason"]},
        },
    },
    "required": ["top3", "summary", "sections", "tip", "videos", "reels_ideas", "lesson_refs", "insta_words", "supports",
                 "school_brief", "marketing_todo"],
}


def build_prompt(news: dict, yt: dict, recent_videos: list[str], today: str,
                 supports: list[dict], schools: dict, recent_reels: list[str], lessons: dict) -> str:
    lines = [
        f"오늘은 {today}입니다. 아래 가게 원장님을 위한 아침 브리핑을 만들어 주세요.",
        "", "## 가게 정보", config.SHOP_PROFILE.strip(), "",
        "## 규칙",
        "- 반드시 아래 후보 기사·후보 영상 중에서만 고르세요. id는 그대로 쓰세요.",
        "- 기사 제목·소개글에 없는 숫자나 사실을 지어내지 마세요. 정보가 적으면 요약을 짧게 쓰고 '자세한 내용은 원문 확인'이라고 하세요.",
        "- 일반론 말고 이 교습소(강서구, 초등 과학실험, 1인 운영, 정원 4명) 입장에서 구체적으로 쓰세요.",
        "- 분야마다 가게에 도움이 될 기사 1~3개를 고르고, 쓸 만한 기사가 없으면 articles를 비워 두세요.",
        "- 단, 교육지원청·지역 상권·업종 트렌드·주변 과학교육은 원장님이 꼭 보는 분야라 후보가 있으면 비우지 말고 "
        "가장 관련 있는 기사를 2~3개(후보가 적으면 1개 이상) 고르세요. 서울시교육청 소식, 서울·강서 아이 체험 프로그램도 해당돼요.",
        f"- 추천 영상 3개 중 최소 1개는 '{config.MUST_CHANNEL}' 채널 후보에서, 오늘 고민·시기에 가장 맞는 것으로 고르세요.",
        f"- 최근 7일 안에 추천한 영상은 피하세요: {', '.join(recent_videos) or '없음'}",
        "- 마케팅 팁은 오늘 바로 따라 할 수 있는 단계로 쓰세요.",
        "- reels_ideas 3개: 반드시 아래 '수업계획안'의 수업에서 찍을 수 있는 장면으로. 앞으로 남은 수업을 우선하고(오늘이 이번 수업의 마지막 날이면 다음 수업 위주), "
        "학년별 수업이 여러 개면 수업마다 1개씩, 전 학년 공통 수업이면 서로 다른 장면 3개로. 수업계획안이 없으면 '뜨는 과학실험 영상'을 참고해 자유롭게.",
        "- 릴스 문구와 유행 요소는 '뜨는 과학실험 영상'과 '수업 레퍼런스 영상'을 참고하고 ref_id에 그 id를 쓰세요. 소재가 실제로 관련 있을 때만 쓰고 아니면 빈 문자열.",
        "- 릴스는 정원 4명 수업에서 원장님이 혼자 찍을 수 있게, 아이 얼굴은 나오지 않게, 초등학생에게 안전하게. 과학 원리와 부위 이름이 틀리지 않게 쓰세요.",
        "- lesson_refs: '수업 레퍼런스 영상' 후보에서만 고르고, 수업이 여러 개면 골고루.",
        f"- 최근 7일 안에 낸 릴스 아이디어와 같은 장면·문구는 피하세요(같은 수업이면 다른 각도로): {' / '.join(recent_reels) or '없음'}",
        "- supports: 후보 공고 중 서울 강서구 소상공인·교육서비스업 1인 교습소가 신청 대상이 될 만한 것만 고르세요. 제조·수출·기술·농업·특정 업종 전용은 빼세요. 없으면 빈 배열.",
        "- marketing_todo: 원장님이 오늘 꼭 할 마케팅 3가지. 오늘 학교 일정(방학·시험·행사), 오늘 뉴스, 마케팅 팁, 릴스 아이디어와 연결하고, "
        "블로그·플레이스·인스타·학부모 안내 등 채널을 나눠서, 1인 운영이라 합쳐 30분 안에 끝나게. 바로 쓸 수 있는 예시 문구를 넣으세요.",
        "- 학교 소식은 '수업 듣는 학생들의 학교'입니다. 이 학교 학부모가 곧 우리 고객이에요.",
        "- school_brief: 우리동네 학교 학사일정·가정통신문을 보고, 방학·시험·행사 시기에 맞춰 교습소가 할 일(특강 일정, 학부모 안내, 수업 시간 조정 등)을 1~4줄로.",
        "- summary(3줄 요약)는 학교 소식·교육지원청·지역 상권·업종 트렌드·주변 과학교육을 우선으로.",
        "- top3는 카톡에 들어갈 핵심 3가지입니다. 마감 7일 이내 해당 지원사업이 있으면 1개를 넣고, 나머지는 뉴스·마케팅으로. 릴스 아이디어는 따로 보내니 넣지 마세요.",
        "", "## 후보 기사",
    ]
    for topic, arts in news.items():
        lines.append(f"\n### {topic}")
        for i, a in enumerate(arts):
            lines.append(f"- id={topic}|{i} | {a['title']} ({a['source']}, {a['published']})"
                         + (f"\n  소개: {a['snippet']}" if a.get("snippet") else ""))
    lines.append(f"\n## 후보 영상 - '{config.MUST_CHANNEL}' 채널")
    for v in yt["must"]:
        lines.append(f"- id={v['id']} | {v['title']} ({v['published']})")
    lines.append("\n## 후보 영상 - 기타 채널")
    for v in yt["general"]:
        lines.append(f"- id={v['id']} | {v['title']} | {v['channel']} ({v['published']})")
    lines.append("\n## 뜨는 과학실험 영상 (이번 주, 조회수 높은 순) - 릴스 아이디어 참고용")
    for v in yt.get("trend", []):
        lines.append(f"- id={v['id']} | {v['title']} | {v['channel']} | {v.get('views', '')}")
    lines.append("\n## 수업계획안")
    for label, key in (("이번 수업", "current"), ("다음 수업", "next")):
        w = lessons.get(key)
        if not w:
            lines.append(f"- {label}: 없음")
            continue
        lines.append(f"- {label} ({w['start']} ~ {w['end']})")
        for le in w["lessons"]:
            lines.append(f"  - {le['grade']}: {le['title']} - {le['concept']}")
    lines.append("\n## 수업 레퍼런스 영상")
    for v in lessons.get("videos", []):
        lines.append(f"- id={v['id']} | 수업: {v['lesson']} | {v['title']} | {v['channel']} | {v['views']}")
    lines.append("\n## 우리동네 초등학교 학사일정 (앞으로 30일)")
    for e in schools.get("schedule", []):
        lines.append(f"- {e['date']} {e['event']} ({', '.join(e['schools'])})")
    lines.append("\n## 우리동네 초등학교 공지·가정통신문 (최근 7일, 제목만)")
    for n in schools.get("notices", []):
        lines.append(f"- {n['date']} [{n['school']} {n['board']}] {n['title']}")
    lines.append("\n## 후보 지원사업 공고 (서울·전국, 진행 중)")
    for s in supports:
        lines.append(f"- id={s['id']} | {s['title']} | {s['field']} | {s['org']} | 신청기간 {s['period']}")
    return "\n".join(lines)


def _claude_cmd() -> list[str]:
    if os.name == "nt":  # 윈도우: npm이 만든 claude.exe를 직접 실행 (따옴표 문제 방지)
        hits = glob.glob(os.path.expandvars(r"%APPDATA%\npm\node_modules\@anthropic-ai\claude-code\**\claude.exe"), recursive=True)
        if hits:
            return [hits[0]]
    return [shutil.which("claude") or "claude"]


def run_claude(prompt: str) -> dict:
    cmd = _claude_cmd() + ["-p", "--model", "sonnet", "--output-format", "json",
                           "--json-schema", json.dumps(SCHEMA, ensure_ascii=False)]
    r = subprocess.run(cmd, input=prompt, capture_output=True, text=True, encoding="utf-8", timeout=1200)
    if r.returncode != 0:
        raise RuntimeError(f"claude 실행 실패: {(r.stderr or r.stdout)[-500:]}")
    out = json.loads(r.stdout)
    if out.get("is_error"):
        raise RuntimeError(f"claude 오류: {str(out.get('result'))[:500]}")
    data = out.get("structured_output")
    if data is None:
        data = json.loads(out["result"])
    return data

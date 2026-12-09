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
        "videos": {
            "type": "array", "minItems": 1, "maxItems": 3,
            "items": {"type": "object", "properties": {
                "id": {"type": "string", "description": "후보 영상 id 그대로"},
                "reason": {"type": "string", "description": "원장님께 추천하는 이유 한 문장"},
            }, "required": ["id", "reason"]},
        },
    },
    "required": ["top3", "summary", "sections", "tip", "videos"],
}


def build_prompt(news: dict, yt: dict, recent_videos: list[str], today: str) -> str:
    lines = [
        f"오늘은 {today}입니다. 아래 가게 원장님을 위한 아침 브리핑을 만들어 주세요.",
        "", "## 가게 정보", config.SHOP_PROFILE.strip(), "",
        "## 규칙",
        "- 반드시 아래 후보 기사·후보 영상 중에서만 고르세요. id는 그대로 쓰세요.",
        "- 기사 제목·소개글에 없는 숫자나 사실을 지어내지 마세요. 정보가 적으면 요약을 짧게 쓰고 '자세한 내용은 원문 확인'이라고 하세요.",
        "- 일반론 말고 이 교습소(강서구, 초등 과학실험, 1인 운영, 정원 4명) 입장에서 구체적으로 쓰세요.",
        "- 분야마다 가게에 도움이 될 기사 1~3개를 고르고, 쓸 만한 기사가 없으면 articles를 비워 두세요.",
        f"- 추천 영상 3개 중 최소 1개는 '{config.MUST_CHANNEL}' 채널 후보에서, 오늘 고민·시기에 가장 맞는 것으로 고르세요.",
        f"- 최근 7일 안에 추천한 영상은 피하세요: {', '.join(recent_videos) or '없음'}",
        "- 마케팅 팁은 오늘 바로 따라 할 수 있는 단계로 쓰세요.",
        "- top3는 카톡에 들어갈 핵심 3가지입니다. 2개는 뉴스, 1개는 마케팅 팁으로.",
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

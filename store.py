"""Upstash Redis(Vercel Storage) 저장소. 대시보드가 여기서 브리핑을 읽어요."""

import json
import os
import time

import requests


def _cmd(*args):
    url, token = os.environ.get("KV_REST_API_URL"), os.environ.get("KV_REST_API_TOKEN")
    if not (url and token):
        return None
    for attempt in range(3):  # 저장소 응답이 잠깐 늦으면 다시 시도
        try:
            r = requests.post(url, headers={"Authorization": f"Bearer {token}"}, json=list(args), timeout=30)
            r.raise_for_status()
            return r.json().get("result")
        except requests.RequestException:
            if attempt == 2:
                raise
            time.sleep(3 * (attempt + 1))


def enabled() -> bool:
    return bool(os.environ.get("KV_REST_API_URL") and os.environ.get("KV_REST_API_TOKEN"))


def get(key):
    return _cmd("GET", key)


def set(key, value):
    return _cmd("SET", key, value)


def save_briefing(b: dict) -> None:
    d = b["date"]
    _cmd("SET", f"briefing:{d}", json.dumps(b, ensure_ascii=False))
    _cmd("SET", "briefing:latest", d)
    _cmd("ZADD", "briefing:dates", int(d.replace("-", "")), d)


def recent_reels(dates: list[str]) -> list[str]:
    """지난 브리핑들에 나온 릴스 아이디어 제목 (같은 소재가 반복되지 않게)."""
    out = []
    for d in dates:
        v = get(f"briefing:{d}")
        if v:
            out += [r["title"] for r in json.loads(v).get("marketing", {}).get("reels_ideas", [])]
    return out


def recent_videos() -> list[dict]:
    v = get("youtube:recent")
    return json.loads(v) if v else []


def save_recent_videos(items: list[dict]) -> None:
    set("youtube:recent", json.dumps(items, ensure_ascii=False))

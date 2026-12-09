"""Upstash Redis(Vercel Storage) 저장소. 대시보드가 여기서 브리핑을 읽어요."""

import json
import os

import requests


def _cmd(*args):
    url, token = os.environ.get("KV_REST_API_URL"), os.environ.get("KV_REST_API_TOKEN")
    if not (url and token):
        return None
    r = requests.post(url, headers={"Authorization": f"Bearer {token}"}, json=list(args), timeout=15)
    r.raise_for_status()
    return r.json().get("result")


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


def recent_videos() -> list[dict]:
    v = get("youtube:recent")
    return json.loads(v) if v else []


def save_recent_videos(items: list[dict]) -> None:
    set("youtube:recent", json.dumps(items, ensure_ascii=False))

"""카카오톡 '나에게 보내기' (필요한 키: REST API 키 1개)"""

import json
import os
from pathlib import Path

import requests

import store

LOCAL = Path(__file__).parent / "kakao_token.json"


def _load_refresh() -> str | None:
    t = store.get("kakao:refresh_token") if store.enabled() else None
    if not t and LOCAL.exists():
        t = json.loads(LOCAL.read_text(encoding="utf-8")).get("refresh_token")
    return t


def save_refresh(token: str) -> None:
    if store.enabled():
        store.set("kakao:refresh_token", token)
    if not os.environ.get("GITHUB_ACTIONS"):
        info = json.loads(LOCAL.read_text(encoding="utf-8")) if LOCAL.exists() else {}
        info["refresh_token"] = token
        LOCAL.write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")


def access_token() -> str:
    refresh = _load_refresh()
    if not refresh:
        raise RuntimeError("카카오 로그인 토큰이 없어요. kakao_setup.py를 먼저 실행해 주세요.")
    r = requests.post("https://kauth.kakao.com/oauth/token", timeout=15, data={
        "grant_type": "refresh_token",
        "client_id": os.environ["KAKAO_REST_API_KEY"],
        "refresh_token": refresh,
    })
    if r.status_code != 200:
        raise RuntimeError(f"카카오 토큰 갱신 실패 ({r.status_code}): {r.json().get('error_description', '')}")
    tok = r.json()
    if tok.get("refresh_token"):  # 약 두 달마다 새 토큰이 와요 → 자동 저장
        save_refresh(tok["refresh_token"])
    return tok["access_token"]


def _send(token: str, template: dict) -> requests.Response:
    return requests.post("https://kapi.kakao.com/v2/api/talk/memo/default/send", timeout=15,
                         headers={"Authorization": f"Bearer {token}"},
                         data={"template_object": json.dumps(template, ensure_ascii=False)})


def _send_list(token: str, title: str, items: list[dict], url: str, button: str) -> None:
    """리스트 형식으로 보내고, 실패하면 글자 형식으로 다시 보내요. items: [{title, description}]"""
    link = {"web_url": url, "mobile_web_url": url}
    r = _send(token, {
        "object_type": "list",
        "header_title": title[:200],
        "header_link": link,
        "contents": [{"title": t["title"][:50], "description": t["description"][:50], "link": link} for t in items[:3]],
        "buttons": [{"title": button, "link": link}],
    })
    if r.status_code == 200:
        print("  - 카톡 발송 완료 (리스트 형식)")
        return
    print(f"  ! 리스트 형식 실패({r.status_code}) → 글자 형식으로 다시 보내요")
    text = title + "\n\n" + "\n".join(f"{i}. {t['title']}" for i, t in enumerate(items[:3], 1))
    r = _send(token, {"object_type": "text", "text": text[:200], "link": link, "button_title": button})
    if r.status_code != 200:
        raise RuntimeError(f"카톡 발송 실패 ({r.status_code}): {r.text[:200]}")
    print("  - 카톡 발송 완료 (글자 형식)")


def send_briefing(title: str, top3: list[dict], reels: list[dict], url: str) -> None:
    """카톡 2통: ① 핵심 3가지 ② 릴스 아이디어 3개 (리스트 한 통에 3줄까지만 들어가서 나눠 보내요)"""
    token = access_token()
    _send_list(token, title, [{"title": t["headline"], "description": t.get("topic", "")} for t in top3], url, "전문보기")
    if len(reels) >= 2:  # 리스트 형식은 2줄 이상이어야 해요
        _send_list(token, "🎬 오늘의 릴스 아이디어 3개",
                   [{"title": r["title"], "description": r["hook"]} for r in reels], f"{url}#reels", "찍는 방법 보기")

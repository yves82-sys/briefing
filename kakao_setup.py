"""
카카오톡 연결 (처음 1번, 또는 연결이 풀렸을 때)

실행:  python kakao_setup.py
  - REST API 키는 비밀값.env 파일에서 읽어요 (원장님이 메모장으로 붙여넣은 값).
  - 브라우저에서 카카오 로그인 → '(선택) 서비스 접근권한 동의' 체크 → 동의하고 계속하기.
  - 받은 로그인 토큰은 저장소(Upstash)와 kakao_token.json에 저장하고, 시험 메시지를 보내요.
  - 키·토큰 값은 화면에 출력하지 않아요.
※ 카카오 앱의 REST API 키 화면에 리다이렉트 URI  http://localhost:8080  등록, 클라이언트 시크릿 OFF.
"""

import json
import os
import sys
import threading
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer

import requests

import kakao
import main as app

REDIRECT_URI = "http://localhost:8080"
received = {}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        if "code" in qs:
            received["code"] = qs["code"][0]
            msg = "카카오 연결 완료! 이 창을 닫아도 돼요."
        elif "error" in qs:
            received["error"] = qs.get("error_description", qs["error"])[0]
            msg = "연결이 취소되었거나 오류가 났어요: " + received["error"]
        else:
            self.send_response(204)
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(f"<meta charset='utf-8'><h2 style='font-family:sans-serif;padding:40px'>{msg}</h2>".encode())

    def log_message(self, *args):
        pass


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    app.load_local_env()
    rest_key = os.environ.get("KAKAO_REST_API_KEY")
    if not rest_key:
        print("비밀값.env 파일에 KAKAO_REST_API_KEY가 없어요. 메모장에서 붙여넣고 저장(Ctrl+S)해 주세요.")
        return

    server = HTTPServer(("localhost", 8080), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    webbrowser.open("https://kauth.kakao.com/oauth/authorize?" + urllib.parse.urlencode({
        "client_id": rest_key, "redirect_uri": REDIRECT_URI, "response_type": "code", "scope": "talk_message"}))
    print("브라우저에서 카카오 로그인 → '(선택) 서비스 접근권한 동의' 체크 → 동의하고 계속하기를 눌러 주세요...")
    while "code" not in received and "error" not in received:
        threading.Event().wait(0.5)
    server.shutdown()
    if "error" in received:
        print(f"❌ {received['error']}")
        return

    r = requests.post("https://kauth.kakao.com/oauth/token", timeout=15, data={
        "grant_type": "authorization_code", "client_id": rest_key,
        "redirect_uri": REDIRECT_URI, "code": received["code"]})
    if r.status_code != 200:
        print(f"❌ 토큰 발급 실패: {r.json().get('error_description', r.status_code)}")
        print("   카카오 REST API 키 화면에서 클라이언트 시크릿(카카오 로그인)이 OFF인지 확인해 주세요.")
        return
    tok = r.json()
    kakao.save_refresh(tok["refresh_token"])

    t = {"object_type": "text", "text": "✅ 씽킹랩 데일리 브리핑 카톡 연결 성공!",
         "link": {"web_url": "https://www.kakao.com", "mobile_web_url": "https://www.kakao.com"}}
    s = kakao._send(tok["access_token"], t)
    print("✅ 연결 성공! 카톡 '나와의 채팅'을 확인해 보세요." if s.status_code == 200
          else "⚠️ 토큰은 받았지만 시험 메시지 실패. 동의 화면에서 '(선택) 서비스 접근권한 동의'를 체크했는지 확인해 주세요.")


if __name__ == "__main__":
    main()

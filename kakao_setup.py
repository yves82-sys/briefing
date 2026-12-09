"""
카카오톡 '나에게 보내기' 최초 1회 설정 도우미

실행:  python kakao_setup.py

1) 카카오 개발자 사이트에서 만든 앱의 'REST API 키'를 붙여넣어요.
2) 브라우저가 열리면 카카오 로그인 → '동의하고 계속하기'를 눌러요.
3) 자동으로 토큰을 받아 kakao_token.json에 저장하고, 시험 메시지를 내 카톡으로 보내요.
4) 화면에 나온 리프레시 토큰을 GitHub 비밀값(KAKAO_REFRESH_TOKEN)에 넣으면 끝!

※ 카카오 앱 설정에 Redirect URI로  http://localhost:8080  을 등록해 두어야 해요.
"""

import json
import threading
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import requests

REDIRECT_URI = "http://localhost:8080"
TOKEN_FILE = Path(__file__).parent / "kakao_token.json"

received = {}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        if "code" in qs:
            received["code"] = qs["code"][0]
            msg = "카카오 연결 완료! 이 창을 닫고 검은 화면(터미널)으로 돌아가세요."
        elif "error" in qs:
            received["error"] = qs.get("error_description", qs["error"])[0]
            msg = "연결이 취소되었거나 오류가 났어요: " + received["error"]
        else:
            self.send_response(204)
            self.end_headers()
            return
        body = f"<html><meta charset='utf-8'><body style='font-family:sans-serif;padding:40px'><h2>{msg}</h2></body></html>"
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(body.encode("utf-8"))

    def log_message(self, *args):
        pass


def ask(title: str, prompt: str) -> str:
    """붙여넣기 쉬운 작은 입력 창을 띄워요. (창을 못 띄우면 터미널에서 입력)"""
    try:
        import tkinter as tk
        from tkinter import simpledialog
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        value = simpledialog.askstring(title, prompt, parent=root)
        root.destroy()
        return (value or "").strip()
    except Exception:
        return input(f"{prompt}\n> ").strip()


def notify(title: str, message: str) -> None:
    try:
        import tkinter as tk
        from tkinter import messagebox
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        messagebox.showinfo(title, message, parent=root)
        root.destroy()
    except Exception:
        pass


def main():
    print("=== 카카오톡 연결 설정 ===\n")
    print("작은 입력 창이 뜨면, 카카오 화면에서 복사한 값을 Ctrl+V로 붙여넣고 [확인]을 누르세요.\n")
    rest_key = ask("1/2 단계", "카카오 개발자 화면의\n【REST API 키】를 붙여넣고 [확인]을 누르세요.")
    if not rest_key:
        print("REST API 키가 입력되지 않아 멈췄어요. 다시 실행해 주세요.")
        return
    secret = ask("2/2 단계", "같은 화면 아래 【클라이언트 시크릿 → 카카오 로그인】의\n코드를 붙여넣고 [확인]을 누르세요.\n(비즈니스 인증 쪽 코드가 아니에요)")

    server = HTTPServer(("localhost", 8080), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    auth_url = "https://kauth.kakao.com/oauth/authorize?" + urllib.parse.urlencode({
        "client_id": rest_key, "redirect_uri": REDIRECT_URI,
        "response_type": "code", "scope": "talk_message",
    })
    print("\n3) 브라우저에서 카카오 로그인 후 '동의하고 계속하기'를 눌러 주세요.")
    print(f"   (브라우저가 안 열리면 이 주소를 복사해서 여세요)\n   {auth_url}\n")
    webbrowser.open(auth_url)

    while "code" not in received and "error" not in received:
        threading.Event().wait(0.5)
    server.shutdown()
    if "error" in received:
        print(f"❌ {received['error']}")
        return

    data = {"grant_type": "authorization_code", "client_id": rest_key,
            "redirect_uri": REDIRECT_URI, "code": received["code"]}
    if secret:
        data["client_secret"] = secret
    resp = requests.post("https://kauth.kakao.com/oauth/token", data=data, timeout=15)
    if resp.status_code != 200:
        print(f"❌ 토큰 발급 실패: {resp.text}")
        return
    tok = resp.json()
    TOKEN_FILE.write_text(json.dumps({"rest_api_key": rest_key, "refresh_token": tok["refresh_token"]},
                                     ensure_ascii=False, indent=2), encoding="utf-8")

    # 시험 메시지 보내기
    template = {"object_type": "text", "text": "✅ 씽킹랩 데일리 브리핑 연결 성공!\n내일 아침부터 여기로 브리핑이 와요.",
                "link": {"web_url": "https://www.kakao.com", "mobile_web_url": "https://www.kakao.com"}}
    r = requests.post("https://kapi.kakao.com/v2/api/talk/memo/default/send",
                      headers={"Authorization": f"Bearer {tok['access_token']}"},
                      data={"template_object": json.dumps(template, ensure_ascii=False)}, timeout=15)
    if r.status_code == 200:
        print("✅ 카톡 '나와의 채팅'에 시험 메시지를 보냈어요. 확인해 보세요!\n")
        notify("연결 성공!", "카톡 '나와의 채팅'에 시험 메시지를 보냈어요.\n토큰은 kakao_token.json 파일에 저장했어요.")
    else:
        print(f"⚠️ 토큰은 받았지만 시험 메시지 전송 실패: {r.text}\n"
              "   카카오 앱의 [동의항목]에서 '카카오톡 메시지 전송'을 켰는지 확인해 주세요.\n")

    print("아래 값을 GitHub 비밀값에 넣어 주세요 (설정안내서 4단계):")
    print(f"  KAKAO_REST_API_KEY   = {rest_key}")
    print(f"  KAKAO_REFRESH_TOKEN  = {tok['refresh_token']}")
    if secret:
        print(f"  KAKAO_CLIENT_SECRET  = (방금 입력한 Client Secret)")
    print("\n※ 이 값들은 비밀번호와 같아요. 다른 사람에게 보여주지 마세요.")


if __name__ == "__main__":
    main()

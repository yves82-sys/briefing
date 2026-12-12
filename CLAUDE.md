# 씽킹랩 데일리 브리핑 봇 — 작업 기록

원장님(코딩 처음)과 함께 만드는 카톡 브리핑 봇. 다음에 이어서 할 때 이 파일부터 읽기.

## 원장님 가게
- 씽킹랩 사고력과학실험 (1인 초등 과학교습소), 서울 강서구 내발산동
- 주 고객: 초등학생 / 과학에 관심 있는 학부모
- 브리핑 이름: 씽킹랩 데일리 브리핑
- 가게 상세 정보는 `config.py`의 SHOP_PROFILE

## 원래 요청 절차 (반드시 이대로)
- 뉴스: 구글 뉴스 RSS (키 불필요, 최근 2일). news.google.com 링크는 원문 주소로 변환. 대시보드엔 전문 금지, AI 요약 + 원문 링크만.
- 분야: 지역 상권 / 업종 트렌드 / 원가 / 정책·지원금 / 플랫폼 / 마케팅 / 업계 동향
- 기사마다: 상세 요약 4~6문장, 핵심 포인트, 사장님께 미치는 영향, 오늘 해볼 일, 원문 링크
- 마케팅: 오늘의 팁(단계 포함), 추천 유튜브 3개(최소 1개는 '이상한마케팅' 채널, 7일 내 중복 피함), 참고 채널('이상한마케팅' 맨 앞), 필수 도구 링크
- 유튜브: 검색 결과 페이지에서 읽기(키 불필요). '이상한마케팅'은 따로 검색, 채널명 정확히 일치만. AI가 빠뜨리면 프로그램이 1개 넣기, 없으면 비우고 문제 목록에 기록.
- AI: Claude **구독** 사용 (API 키 아님). `claude -p --model sonnet --output-format json --json-schema ...`. 분야별 후보 약 20건. `--bare` 쓰지 말 것.
- 자동 실행: GitHub Actions 예약 실행(알람시계 역할만). 인증은 `claude setup-token` 토큰 → CLAUDE_CODE_OAUTH_TOKEN.
- 대시보드: Next.js → Vercel(무료) 배포. 저장은 Vercel Storage의 Upstash Redis(무료, Prefix KV, Sensitive 끔).
- 카톡: 나에게 보내기, REST API 키 1개만. 리스트 템플릿 + [전문보기], 실패 시 텍스트로 재전송. 토큰 저장·자동 갱신.
- 카카오 콘솔: 클라이언트 시크릿(카카오 로그인) **OFF**. 링크 도메인은 앱 → 제품 링크 관리 → 웹 도메인.
- 키·토큰 값은 채팅/화면에 출력 금지. 원장님이 메모장으로 파일에 직접 붙여넣기.
- PowerShell 5.1 스크립트에 한글 있으면 UTF-8 BOM.

## 구조 (2026-12-09 재설계)
- `web/` : Next.js 대시보드 (Vercel 배포). Redis에서 브리핑을 읽어 보여줌. 환경변수 없으면 샘플 데이터.
- 루트 파이썬 : `main.py`(전체 실행), `collect.py`(뉴스·유튜브), `summarize.py`(claude -p), `store.py`(Upstash), `kakao.py`, `config.py`, `tips.py`, `kakao_setup.py`
- `.github/workflows/daily-briefing.yml` : 매일 06:40 KST 실행
- Redis 키: `briefing:latest`, `briefing:<날짜>`, `briefing:dates`(정렬집합), `kakao:refresh_token`, `youtube:recent`
- 비밀값 파일: `비밀값.env` (git 제외). GitHub에는 `gh secret set -f`로 올림.

## 계정·주소
- GitHub 저장소: yves82-sys/briefing (공개)
- 카카오 앱: 씽킹랩 브리핑 (ID 1686682), 리다이렉트 URI http://localhost:8080

## 설치된 도구 (이 PC)
- Python 3.12 (`%LOCALAPPDATA%\Programs\Python\Python312\python.exe`), Git, Node.js 26, Claude Code CLI, Vercel CLI, GitHub CLI(gh)
- 새 셸에서 PATH가 안 잡히면 `C:\Program Files\nodejs`, `%APPDATA%\npm`, `C:\Program Files\GitHub CLI` 추가

## 진행 상황
- [x] 1차로 잘못 만든 것(AI 없음, GitHub Pages) 점검 → 원래 절차로 재설계 결정
- [x] 프로그램 설치
- [x] 옛 파일 삭제 (templates/, docs/, 설정안내.md, tips.py, 옛 main.py)
- [x] Next.js 코드 작성 (web/). 로컬 npm install은 OneDrive 때문에 너무 느려서 안 함 → Vercel 서버에서 빌드
- [x] 실제 뉴스·유튜브 수집 확인 (7분야 후보 충분, 이상한마케팅 후보 28개). 원가 분야만 5건으로 적음
- [x] 구글 뉴스 원문 주소 변환은 보안 검사에 막혀 포기 → 구글 뉴스 링크(누르면 원문 이동) + RSS 소개글 사용
- [x] 비밀값.env 채움 (KAKAO_REST_API_KEY, CLAUDE_CODE_OAUTH_TOKEN, VERCEL_TOKEN, GH_TOKEN)
- [x] vercel login은 컴퓨터 이름(한글) 때문에 오류 → VERCEL_TOKEN으로 `vercel ... --token` 사용
- [x] AI 요약 시험 성공 (last_briefing.json)
- [x] Vercel 배포: https://thinkinglab-briefing.vercel.app (프로젝트 thinkinglab-briefing, 팀 yves82-5985)
- [x] GitHub 비밀값 CLAUDE_CODE_OAUTH_TOKEN, KAKAO_REST_API_KEY / 변수 DASHBOARD_URL 등록 (gh, GH_TOKEN)
- [x] 카카오 제품 링크 관리에 웹 도메인 등록 (원장님)
- [x] Upstash 연결 (원장님) → vercel env pull(web/.env.local) → KV 비밀값 GitHub 등록 → 재배포
- [x] 카카오 refresh token을 Redis(kakao:refresh_token)에 저장
- [x] 로컬 전체 실행 → 대시보드에 실제 브리핑 표시, 카톡 리스트 형식 발송 성공 (2026-12-09)
- [x] GitHub Actions 수동 실행 성공 (run 48308549669): 수집→AI→저장→카톡 리스트 발송. 매일 06:40 KST 자동 실행
- 주의: PowerShell에서 `값 | gh secret set`으로 넣으면 앞에 BOM이 붙음 → `--body` 사용. main.py clean_env()가 BOM 제거

## 2차 수정 (2026-12-09, 원장님 요청)
- 카톡 7:30 도착: cron 21:45 UTC(06:45) 시작 → main.wait_until_send_time()이 config.SEND_TIME(7:30)까지 대기 (예약 실행일 때만)
- 매주 월요일: weekly_reels(이번 주 릴스 4개 기획) 대시보드 맨 위 + 카톡 top3 (테스트: `python main.py --monday`)
- 매일: reels_ideas 5개 — 유튜브 이번 주 업로드 과학실험 영상(config.TREND_QUERIES, 조회수순) 참고
- 지원사업: 기업마당 bizinfo 목록 HTML(키 불필요) → 서울·전국·진행 중만 → AI가 업종·지역 해당분 선택 → 마감 임박순, D-7 이내 주황 강조
- 색감: 파랑 #1f5fbf + 주황 #f2811d (원장님이 실제 브랜드 색 코드 주면 web/app/globals.css 변경)

## 3차 수정 (2026-12-09)
- 우리동네 학교(schools.py, config.SCHOOLS 5곳): 나이스 학사일정 30일(키 불필요) + 학교 홈페이지 공지사항·가정통신문 7일(/dggb/module/board/selectBoardListAjax.do POST)
- 분야 추가: 교육지원청(교육지원청 홈페이지는 외부 접속 막힘 → 구글 뉴스), 주변 과학교육
- 대시보드 앞쪽: 3줄 요약 → 학교 → config.FRONT_TOPICS(교육지원청, 지역 상권, 업종 트렌드, 주변 과학교육) → 릴스·지원사업 → 나머지

## 4차 수정 (2026-12-09)
- 학교 = 수업 듣는 학생들 학교 8곳: 발산초, 내발산초, 수명초, 화일초, 탑산초, 유석초, 우장초, 공항초 (config.SCHOOLS)
- 오늘의 마케팅 할 일 3개(marketing_todo, 합쳐 30분 이내, 예시 문구 포함) → 대시보드 3줄 요약 바로 아래

## 5차 수정 (2026-12-12)
- 월요일 릴스 4개 기획(weekly_reels, --monday) 삭제 → **매일 릴스 아이디어 3개**(reels_ideas: 첫 3초 문구·장면 순서·올릴 글·해시태그·참고 영상), 최근 7일 소재는 피함
- 대시보드: 오늘의 마케팅 할 일 → 릴스 3개(#reels) → 학교 순서
- 카톡 2통: ① 핵심 3가지 ② 릴스 아이디어 3개 (리스트 템플릿이 한 통에 3줄까지라 나눔)
- 작업 폴더: C:\Users\yves8\브리핑봇

## 6차 수정 (2026-12-12) 수업계획안 연동
- lessons.py: 수업계획/YYYY-MM.json (git 제외) → `python lessons.py 2026-12` 로 Upstash `lessons:YYYY-MM`에 저장. 봇은 Upstash에서 읽음
- **매달 원장님이 계획안 이미지를 채팅에 올리면** 같은 형식 JSON으로 만들고 위 명령 실행. queries=유튜브 검색어, match=제목에 있어야 할 낱말(엉뚱한 영상 거르기). 검색어는 꼭 시험해 볼 것 (예: "꼬막 해부"는 요리 영상만 나옴 → "조개 해부")
- 대시보드 "수업 맞춤 레퍼런스"(lesson_refs, insta_words) → 릴스 3개(수업계획안 기준)
- 네이버는 Claude 브라우저에서 접속 막힘 → 플레이스 소식 자동 읽기 안 함

## 다시 할 때 쓰는 명령 (scratchpad가 지워졌으면 다시 만들기)
- 비밀값 읽기: 비밀값.env + web/.env.local 을 환경변수로 (값 출력 금지)
- 배포: web 폴더에서 `vercel deploy --prod --yes --token <VERCEL_TOKEN>`
- GitHub 비밀값: `<값> | gh secret set 이름 -R yves82-sys/briefing` (GH_TOKEN 환경변수)
- 수동 실행: `gh workflow run daily-briefing.yml -R yves82-sys/briefing`
- [ ] AI 요약 (원장님: claude setup-token 승인)
- [ ] 카톡 발송 (원장님: 클라이언트 시크릿 OFF)
- [ ] Vercel 배포 + Upstash (원장님: 가입·승인·연결)
- [ ] GitHub 알람시계 + 비밀값 + 카톡 도착 확인

## 주의 (지난 실수)
- 2026-12-09: 카카오 콘솔 화면 글을 읽다가 REST API 키·시크릿이 작업 기록에 찍힘. 콘솔에서 get_page_text 쓰지 말 것.
- "클로드 api 안쓸거야" = 유료 API 대신 구독 쓰자는 뜻이었음.

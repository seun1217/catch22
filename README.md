# deepread — 깊이 읽기 PDF 생성기

영어 원문을 넣으면 **상세 해설 · close reading 주석 · 문단별 한국어 번역**이 달린
읽기 좋은 PDF를 만들어 주는 앱입니다. Claude API(`claude-opus-4-8`)로 문단을
분석하고, Chromium(Playwright)으로 조판된 PDF를 생성합니다.

생성되는 PDF의 구성:

1. **표지** — 제목, 작가, 생성 정보
2. **작품 해설** — 작품·작가 소개, 핵심 주제, 문체와 시대적 맥락
3. **본문** — 문단마다
   - 영어 원문 (어려운 표현에 밑줄 + 주석 번호)
   - **주석**: 어휘/숙어/문법/인유/문체/배경 분류별 close reading 노트
   - **번역**: 자연스러운 한국어 번역
   - **해설**: 서사 구조, 아이러니, 복선 등에 대한 문단 단위 해설

## 설치

```bash
pip install -r requirements.txt
playwright install chromium        # Chromium이 이미 있으면 생략
python scripts/fetch_fonts.py      # 한글 폰트 (최초 실행 시 자동으로도 받음)
export ANTHROPIC_API_KEY=sk-ant-...   # 웹 UI에서 직접 입력해도 됨
```

## 가장 간단한 사용법 — 드래그앤드롭

```bash
python run_app.py        # 또는: python -m deepread
```

브라우저가 자동으로 열립니다. **원서 PDF(또는 .txt)를 화면에 끌어다 놓으면** 끝:

- 파일명에서 제목이 자동으로 채워집니다.
- PDF는 **페이지 범위**를 지정할 수 있습니다 (표지·목차를 건너뛰면 결과가 좋아집니다).
- API 키가 환경변수에 없으면 화면에 입력란이 나타납니다 (해당 작업에만 사용, 저장 안 함).
- 진행률을 보다가 완료되면 해설본 PDF를 내려받습니다.

스캔 이미지 PDF(텍스트 레이어 없음)는 지원하지 않습니다 — OCR을 먼저 거쳐 주세요.

## 사용법 — CLI

```bash
# PDF를 바로 입력 (표지 8쪽 건너뛰고 본문부터)
python -m deepread book.pdf -o out.pdf --title "Catch-22" --first-page 9

# 레이아웃만 먼저 확인 (API 호출 없음, 무료)
python -m deepread input.txt -o layout.pdf --title "Catch-22" --demo

# 앞 5개 문단만 실제 분석해서 품질·비용 미리보기
python -m deepread input.txt -o preview.pdf --title "Catch-22" \
    --author "Joseph Heller" --max-paragraphs 5

# 전체 생성
python -m deepread input.txt -o catch22-deepread.pdf \
    --title "Catch-22" --author "Joseph Heller"
```

주요 옵션:

| 옵션 | 설명 |
|---|---|
| `--max-paragraphs N` | 앞 N개 문단만 처리 (비용 확인용) |
| `--max-chunk-chars N` | API 호출 1회당 원문 분량 (기본 4500자) |
| `--skip-overview` | 서두 작품 해설 생략 |
| `--html-out out.html` | 중간 HTML도 저장 (직접 수정 후 인쇄 가능) |
| `--demo` | API 호출 없이 데모 데이터로 레이아웃 확인 |
| `--first-page` / `--last-page` | PDF 입력 시 처리할 페이지 범위 |

## 사용법 — 웹 UI

```bash
uvicorn deepread.web:app --port 8000
```

브라우저에서 `http://127.0.0.1:8000` 접속 → 제목 입력, 원문 붙여넣기(또는 .txt 업로드)
→ 진행 상황을 보면서 완료되면 PDF 다운로드.

## 웹 배포 — 링크로 접속하기

저장소에 Dockerfile과 Render 블루프린트(`render.yaml`)가 포함되어 있어
원클릭으로 공개 URL을 만들 수 있습니다.

**Render (권장, 무료 플랜 가능):**

1. 아래 링크를 열고 GitHub 계정으로 로그인 → 저장소 연결 → **Apply**:

   👉 <https://render.com/deploy?repo=https://github.com/seun1217/catch22>

2. 환경변수 입력 화면에서:
   - `ANTHROPIC_API_KEY` — **비워 두면** 사용자가 화면에서 자기 키를 입력하는
     방식으로 동작합니다(공개 URL에 더 안전). 서버 공용 키를 넣을 수도 있습니다.
   - `DEEPREAD_ACCESS_CODE` — 설정하면 이 코드를 아는 사람만 사용할 수 있습니다.
     **서버에 API 키를 넣었다면 반드시 설정하세요** (모르는 사람이 링크로 들어와
     내 크레딧을 소모하는 것을 방지).
3. 빌드가 끝나면 `https://deepread-xxxx.onrender.com` 형태의 링크가 생깁니다.

Dockerfile은 표준 컨테이너이므로 Railway, Fly.io, Google Cloud Run 등
어디에나 같은 방식으로 배포됩니다.

배포 시 참고:

- 무료 플랜은 15분 유휴 시 잠들었다가 첫 접속에 수십 초 걸려 깨어납니다.
- Chromium 렌더링 때문에 메모리 512MB(무료 플랜)에서는 아주 긴 책이 실패할 수
  있습니다. 장편 전체를 자주 돌리면 starter 이상 플랜을 권합니다.
- 생성된 PDF는 서버 임시 저장소에 있으므로 완료되면 바로 내려받으세요.

## 비용과 시간에 대해

- 문단 4~6개 묶음마다 Claude API를 1회 호출합니다. 장편 소설 전체는 호출 수백 회,
  수 시간과 상당한 API 비용이 들 수 있습니다.
- 반드시 `--max-paragraphs 5` 같은 미리보기로 품질과 비용을 확인한 뒤
  챕터 단위로 나눠 돌리는 것을 권합니다.

## 저작권 안내

이 도구는 사용자가 제공한 텍스트를 처리합니다. 저작권이 있는 작품은 본인의 개인
학습 목적 범위에서만 사용하고, 생성된 번역·해설본을 배포하지 마세요.

## 라이선스

- 코드: MIT
- 폰트: Noto Sans KR / Noto Serif KR (SIL Open Font License) — 최초 실행 시
  자동 다운로드되며 `deepread/assets/fonts/OFL-NotoKR.txt`에 라이선스가 포함됩니다.

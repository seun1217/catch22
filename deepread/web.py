"""deepread 웹 인터페이스 (FastAPI).

실행:
    python -m deepread            # 서버 시작 + 브라우저 자동 열기
    uvicorn deepread.web:app --port 8000
"""

import os
import threading
import uuid
from pathlib import Path
from tempfile import mkdtemp

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse

from .extract import extract_pdf_text
from .pipeline import generate

app = FastAPI(title="deepread")

# 공개 배포 시 무단 사용(서버 API 키·컴퓨팅 소모)을 막는 간단한 접근 코드.
# 환경변수 DEEPREAD_ACCESS_CODE가 설정되어 있으면 작업 접수 시 일치해야 한다.
_ACCESS_CODE = os.environ.get("DEEPREAD_ACCESS_CODE", "")
_MAX_UPLOAD_BYTES = 25 * 1024 * 1024  # 25MB

_JOBS: dict[str, dict] = {}
_LOCK = threading.Lock()
_INDEX_HTML = (Path(__file__).parent / "templates" / "index.html").read_text(
    encoding="utf-8"
)


def _run_job(
    job_id: str,
    text: str | None,
    pdf_bytes: bytes | None,
    params: dict,
) -> None:
    def progress(stage: str, done: int, total: int) -> None:
        with _LOCK:
            job = _JOBS[job_id]
            job["stage"] = stage
            job["done"] = done
            job["total"] = total

    try:
        if pdf_bytes is not None:
            progress("PDF에서 텍스트 추출 중", 0, 1)
            text = extract_pdf_text(
                pdf_bytes,
                first_page=params.get("first_page"),
                last_page=params.get("last_page"),
            )
        assert text is not None
        out_dir = Path(mkdtemp(prefix="deepread-web-"))
        out_pdf = out_dir / "deepread.pdf"
        result = generate(
            text=text,
            title=params["title"],
            author=params.get("author") or None,
            out_pdf=out_pdf,
            demo=params.get("demo", False),
            api_key=params.get("api_key") or None,
            max_paragraphs=params.get("max_paragraphs"),
            skip_overview=params.get("skip_overview", False),
            progress=progress,
        )
        with _LOCK:
            _JOBS[job_id].update(status="done", pdf=str(out_pdf), result=result)
    except Exception as e:  # noqa: BLE001 — 작업 스레드 최상위에서 사용자에게 보고
        with _LOCK:
            _JOBS[job_id].update(status="error", error=str(e))


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return _INDEX_HTML


@app.get("/api/config")
def config() -> dict:
    has_env_key = bool(
        os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")
    )
    return {"has_env_key": has_env_key, "require_access_code": bool(_ACCESS_CODE)}


@app.post("/api/jobs")
async def create_job(
    title: str = Form(...),
    author: str = Form(""),
    text: str = Form(""),
    file: UploadFile | None = File(None),
    demo: bool = Form(False),
    api_key: str = Form(""),
    max_paragraphs: int | None = Form(None),
    first_page: int | None = Form(None),
    last_page: int | None = Form(None),
    skip_overview: bool = Form(False),
    access_code: str = Form(""),
) -> JSONResponse:
    if _ACCESS_CODE and access_code.strip() != _ACCESS_CODE:
        raise HTTPException(status_code=403, detail="접근 코드가 올바르지 않습니다.")
    pdf_bytes: bytes | None = None
    if file is not None and file.filename:
        raw = await file.read()
        if len(raw) > _MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail="파일이 25MB를 넘습니다. 페이지를 나눠서 올려주세요.",
            )
        name = file.filename.lower()
        if name.endswith(".pdf") or raw[:5] == b"%PDF-":
            pdf_bytes = raw
        else:
            try:
                text = raw.decode("utf-8")
            except UnicodeDecodeError:
                text = raw.decode("utf-8", errors="replace")
    if pdf_bytes is None and not text.strip():
        raise HTTPException(
            status_code=422, detail="PDF/텍스트 파일을 끌어다 놓거나 텍스트를 붙여넣어 주세요."
        )
    if not title.strip():
        raise HTTPException(status_code=422, detail="작품 제목을 입력해 주세요.")
    if not demo and not api_key.strip() and not os.environ.get("ANTHROPIC_API_KEY") \
            and not os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        raise HTTPException(
            status_code=422,
            detail="Anthropic API 키를 입력하거나, 데모 모드를 선택하세요.",
        )

    job_id = uuid.uuid4().hex[:12]
    with _LOCK:
        _JOBS[job_id] = {"status": "running", "stage": "대기 중", "done": 0, "total": 1}
    params = {
        "title": title.strip(),
        "author": author.strip(),
        "demo": demo,
        "api_key": api_key.strip(),
        "max_paragraphs": max_paragraphs,
        "first_page": first_page,
        "last_page": last_page,
        "skip_overview": skip_overview,
    }
    threading.Thread(
        target=_run_job, args=(job_id, text or None, pdf_bytes, params), daemon=True
    ).start()
    return JSONResponse({"job_id": job_id})


@app.get("/api/jobs/{job_id}")
def job_status(job_id: str) -> dict:
    with _LOCK:
        job = _JOBS.get(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="작업을 찾을 수 없습니다.")
        return {k: v for k, v in job.items() if k != "pdf"}


@app.get("/api/jobs/{job_id}/pdf")
def job_pdf(job_id: str) -> FileResponse:
    with _LOCK:
        job = _JOBS.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="작업을 찾을 수 없습니다.")
    if job.get("status") != "done":
        raise HTTPException(status_code=409, detail="아직 PDF가 준비되지 않았습니다.")
    return FileResponse(
        job["pdf"], media_type="application/pdf", filename="deepread.pdf"
    )


def launch(port: int = 8770, open_browser: bool = True) -> None:
    """서버를 시작하고 기본 브라우저를 연다 (코드 없이 쓰는 실행 경로)."""
    import webbrowser

    import uvicorn

    url = f"http://127.0.0.1:{port}"
    if open_browser:
        threading.Timer(1.2, webbrowser.open, args=(url,)).start()
    print(f"deepread 실행 중: {url}  (종료: Ctrl+C)")
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")

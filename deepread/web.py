"""deepread 웹 인터페이스 (FastAPI).

실행:
    uvicorn deepread.web:app --host 127.0.0.1 --port 8000
"""

import threading
import uuid
from pathlib import Path
from tempfile import mkdtemp

from fastapi import FastAPI, HTTPException, UploadFile, Form, File
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse

from .pipeline import generate

app = FastAPI(title="deepread")

_JOBS: dict[str, dict] = {}
_LOCK = threading.Lock()
_INDEX_HTML = (Path(__file__).parent / "templates" / "index.html").read_text(
    encoding="utf-8"
)


def _run_job(job_id: str, text: str, params: dict) -> None:
    def progress(stage: str, done: int, total: int) -> None:
        with _LOCK:
            job = _JOBS[job_id]
            job["stage"] = stage
            job["done"] = done
            job["total"] = total

    try:
        out_dir = Path(mkdtemp(prefix="deepread-web-"))
        out_pdf = out_dir / "deepread.pdf"
        result = generate(
            text=text,
            title=params["title"],
            author=params.get("author") or None,
            out_pdf=out_pdf,
            demo=params.get("demo", False),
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


@app.post("/api/jobs")
async def create_job(
    title: str = Form(...),
    author: str = Form(""),
    text: str = Form(""),
    file: UploadFile | None = File(None),
    demo: bool = Form(False),
    max_paragraphs: int | None = Form(None),
    skip_overview: bool = Form(False),
) -> JSONResponse:
    if file is not None and file.filename:
        raw = await file.read()
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            text = raw.decode("utf-8", errors="replace")
    if not text.strip():
        raise HTTPException(status_code=422, detail="텍스트를 입력하거나 파일을 올려주세요.")
    if not title.strip():
        raise HTTPException(status_code=422, detail="작품 제목을 입력해 주세요.")

    job_id = uuid.uuid4().hex[:12]
    with _LOCK:
        _JOBS[job_id] = {"status": "running", "stage": "대기 중", "done": 0, "total": 1}
    params = {
        "title": title.strip(),
        "author": author.strip(),
        "demo": demo,
        "max_paragraphs": max_paragraphs,
        "skip_overview": skip_overview,
    }
    threading.Thread(
        target=_run_job, args=(job_id, text, params), daemon=True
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

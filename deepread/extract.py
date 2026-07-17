"""PDF에서 본문 텍스트를 추출하고 문단을 복원한다.

PDF에는 문단 구조가 없으므로 줄 길이·문장부호 휴리스틱으로 문단을 복원한다.
스캔 이미지 PDF(텍스트 레이어 없음)는 지원하지 않는다.
"""

import io
import re

from pypdf import PdfReader

# 페이지 번호("12", "3 / 154"), 로마 숫자, "Page 12" 등 본문이 아닌 한 줄짜리 잡음
_NOISE_LINE = re.compile(
    r"^(\d{1,4}( ?/ ?\d{1,4})?|[ivxlcdm]{1,7}|page \d+)$", re.IGNORECASE
)
_SENTENCE_END = (".", "!", "?", "”", "’", '"', "'", ":", ")")


def extract_pdf_text(
    data: bytes,
    first_page: int | None = None,
    last_page: int | None = None,
) -> str:
    """PDF 바이트에서 텍스트를 추출해 빈 줄로 구분된 문단 문자열로 반환한다.

    first_page/last_page는 1부터 세는 페이지 번호(양 끝 포함)."""
    reader = PdfReader(io.BytesIO(data))
    n = len(reader.pages)
    start = max(1, first_page or 1)
    end = min(n, last_page or n)
    if start > end:
        raise ValueError(f"페이지 범위가 잘못되었습니다: {start}–{end} (전체 {n}쪽)")

    lines: list[str] = []
    for i in range(start - 1, end):
        page_text = reader.pages[i].extract_text() or ""
        lines.extend(page_text.split("\n"))
        lines.append("")  # 페이지 경계는 약한 문단 경계로 취급

    text = _reflow(lines)
    if not text.strip():
        raise ValueError(
            "PDF에서 텍스트를 추출하지 못했습니다. "
            "스캔 이미지 PDF라면 OCR을 먼저 거친 파일을 사용하세요."
        )
    return text


def _reflow(lines: list[str]) -> str:
    """줄 목록을 문단으로 재조립한다."""
    widths = sorted(len(l.rstrip()) for l in lines if l.strip())
    typical = widths[len(widths) // 2] if widths else 80  # 중앙값 줄 길이

    paragraphs: list[str] = []
    buf: list[str] = []

    def flush() -> None:
        if buf:
            paragraphs.append(" ".join(buf))
            buf.clear()

    for line in lines:
        s = line.strip()
        if not s:
            flush()
            continue
        if _NOISE_LINE.match(s):
            continue
        if buf and buf[-1].endswith("-"):
            # 행말 하이픈으로 잘린 단어 복원
            buf[-1] = buf[-1][:-1] + s
        else:
            buf.append(s)
        # 줄이 눈에 띄게 짧고 문장부호로 끝나면 문단 끝으로 판단
        if len(line.rstrip()) < typical * 0.7 and s.endswith(_SENTENCE_END):
            flush()

    flush()
    # 페이지 경계에서 문장이 중간에 끊긴 채 분리된 문단을 다시 잇는다.
    merged: list[str] = []
    for para in paragraphs:
        if merged and not merged[-1].endswith(_SENTENCE_END):
            merged[-1] = merged[-1] + " " + para
        else:
            merged.append(para)
    return "\n\n".join(p for p in merged if len(p.split()) >= 2)


def pdf_page_count(data: bytes) -> int:
    return len(PdfReader(io.BytesIO(data)).pages)

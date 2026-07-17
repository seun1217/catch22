"""입력 텍스트를 문단으로 나누고 API 호출 단위(청크)로 묶는다."""

import re


def split_paragraphs(text: str) -> list[str]:
    """빈 줄 기준으로 문단을 나눈다.

    구텐베르크 텍스트처럼 문단 내부가 하드랩된 경우 줄바꿈을 공백으로 합친다.
    """
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    blocks = re.split(r"\n\s*\n", normalized)
    paragraphs = []
    for block in blocks:
        joined = " ".join(line.strip() for line in block.split("\n") if line.strip())
        joined = re.sub(r"\s+", " ", joined).strip()
        if joined:
            paragraphs.append(joined)
    return paragraphs


def chunk_paragraphs(
    paragraphs: list[str],
    max_chars: int = 4500,
    max_paragraphs: int = 6,
) -> list[list[tuple[int, str]]]:
    """(문단 번호, 문단 텍스트) 목록을 청크로 묶는다. 번호는 1부터."""
    chunks: list[list[tuple[int, str]]] = []
    current: list[tuple[int, str]] = []
    current_chars = 0
    for i, para in enumerate(paragraphs, start=1):
        # 비정상적으로 긴 단일 문단도 자체 청크로는 항상 수용한다.
        if current and (
            current_chars + len(para) > max_chars or len(current) >= max_paragraphs
        ):
            chunks.append(current)
            current = []
            current_chars = 0
        current.append((i, para))
        current_chars += len(para)
    if current:
        chunks.append(current)
    return chunks

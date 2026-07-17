"""텍스트 → 분석 → HTML → PDF 전체 파이프라인."""

from pathlib import Path
from typing import Callable, Optional

from .analyzer import ClaudeAnalyzer, DemoAnalyzer
from .chunking import chunk_paragraphs, split_paragraphs
from .models import AnalyzedDocument, AnalyzedParagraph, ParagraphAnalysis
from .pdf import html_to_pdf
from .render import render_document

ProgressCallback = Callable[[str, int, int], None]  # (단계 설명, 완료 수, 전체 수)


def generate(
    text: str,
    title: str,
    out_pdf: str | Path,
    author: Optional[str] = None,
    demo: bool = False,
    api_key: Optional[str] = None,
    max_paragraphs: Optional[int] = None,
    max_chunk_chars: int = 4500,
    skip_overview: bool = False,
    html_out: Optional[str | Path] = None,
    progress: Optional[ProgressCallback] = None,
) -> dict:
    """영어 텍스트로부터 해설·주석·번역 PDF를 생성한다."""

    def report(stage: str, done: int, total: int) -> None:
        if progress:
            progress(stage, done, total)

    paragraphs = split_paragraphs(text)
    if not paragraphs:
        raise ValueError("입력에서 문단을 찾지 못했습니다. 텍스트를 확인하세요.")
    if max_paragraphs:
        paragraphs = paragraphs[:max_paragraphs]

    analyzer = DemoAnalyzer() if demo else ClaudeAnalyzer(api_key=api_key)
    chunks = chunk_paragraphs(paragraphs, max_chars=max_chunk_chars)
    total_steps = len(chunks) + (0 if skip_overview else 1)
    done = 0

    overview = None
    if not skip_overview:
        report("작품 해설 생성 중", done, total_steps)
        overview = analyzer.overview("\n\n".join(paragraphs), title, author)
        done += 1

    by_index: dict[int, ParagraphAnalysis] = {}
    for chunk in chunks:
        first, last = chunk[0][0], chunk[-1][0]
        report(f"문단 {first}–{last} 분석 중", done, total_steps)
        result = analyzer.analyze_chunk(
            chunk, title, author, total_paragraphs=len(paragraphs)
        )
        for pa in result.paragraphs:
            by_index[pa.index] = pa
        done += 1

    analyzed: list[AnalyzedParagraph] = []
    missing: list[int] = []
    for i, para_text in enumerate(paragraphs, start=1):
        analysis = by_index.get(i)
        if analysis is None:
            # 모델이 번호를 빠뜨린 경우에도 원문은 문서에 남긴다.
            missing.append(i)
            analysis = ParagraphAnalysis(
                index=i,
                korean_translation="(이 문단의 분석이 누락되었습니다.)",
                annotations=[],
            )
        analyzed.append(
            AnalyzedParagraph(index=i, english=para_text, analysis=analysis)
        )

    doc = AnalyzedDocument(
        title=title, author=author, overview=overview, paragraphs=analyzed
    )

    report("PDF 렌더링 중", done, total_steps)
    html = render_document(doc)
    if html_out:
        Path(html_out).write_text(html, encoding="utf-8")
    html_to_pdf(html, out_pdf)
    report("완료", total_steps, total_steps)

    return {
        "paragraphs": len(paragraphs),
        "chunks": len(chunks),
        "missing_paragraphs": missing,
        "pdf": str(out_pdf),
    }

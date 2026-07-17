"""분석 결과를 인쇄용 HTML로 렌더링한다."""

import html
import re
from datetime import date
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .fonts import ensure_fonts
from .models import AnalyzedDocument, Annotation

TEMPLATE_DIR = Path(__file__).parent / "templates"

CATEGORY_LABELS = {
    "vocab": "어휘",
    "idiom": "숙어",
    "grammar": "문법",
    "allusion": "인유",
    "style": "문체",
    "culture": "배경",
}


def highlight_annotations(english: str, annotations: list[Annotation]) -> str:
    """주석 표현을 원문에서 찾아 <span class="anno">…<sup>n</sup></span>으로 감싼다.

    겹치는 매칭은 먼저 배정된 주석이 우선한다. 매칭 실패한 주석은 하이라이트 없이
    주석 목록에만 표시된다.
    """
    matches: list[tuple[int, int, int]] = []  # (start, end, 주석 번호)
    for n, ann in enumerate(annotations, start=1):
        if not ann.phrase.strip():
            continue
        pattern = re.compile(re.escape(ann.phrase), re.IGNORECASE)
        for m in pattern.finditer(english):
            span = (m.start(), m.end())
            if all(span[1] <= s or span[0] >= e for s, e, _ in matches):
                matches.append((span[0], span[1], n))
                break
    matches.sort()

    parts: list[str] = []
    pos = 0
    for start, end, n in matches:
        parts.append(html.escape(english[pos:start]))
        parts.append(
            f'<span class="anno">{html.escape(english[start:end])}'
            f"<sup>{n}</sup></span>"
        )
        pos = end
    parts.append(html.escape(english[pos:]))
    return "".join(parts)


def render_document(doc: AnalyzedDocument) -> str:
    fonts = ensure_fonts(quiet=True)
    env = Environment(
        loader=FileSystemLoader(TEMPLATE_DIR),
        autoescape=select_autoescape(["html", "j2"]),
    )
    template = env.get_template("document.html.j2")
    return template.render(
        doc=doc,
        highlight=highlight_annotations,
        category_labels=CATEGORY_LABELS,
        generated_on=date.today().isoformat(),
        sans_font=fonts.get("NotoSansKR.ttf"),
        serif_font=fonts.get("NotoSerifKR.ttf"),
    )

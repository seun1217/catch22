"""HTML을 Chromium(Playwright)으로 PDF로 변환한다."""

import os
import tempfile
from pathlib import Path

from playwright.sync_api import Playwright, sync_playwright

FOOTER = (
    '<div style="width:100%; text-align:center; font-size:8px; color:#8a847c;">'
    '<span class="pageNumber"></span> / <span class="totalPages"></span></div>'
)
EMPTY_HEADER = "<div></div>"


def _launch_chromium(p: Playwright):
    """Playwright 관리 Chromium을 쓰되, 버전 불일치 시 시스템 Chromium으로 폴백한다.

    폴백 후보: DEEPREAD_CHROMIUM 환경변수 → /opt/pw-browsers/chromium (관리형 환경).
    """
    candidates = [
        os.environ.get("DEEPREAD_CHROMIUM"),
        "/opt/pw-browsers/chromium",
    ]
    try:
        return p.chromium.launch()
    except Exception:
        for candidate in candidates:
            if candidate and Path(candidate).exists():
                return p.chromium.launch(executable_path=candidate)
        raise


def html_to_pdf(html: str, out_path: str | Path) -> Path:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="deepread-") as tmp:
        html_file = Path(tmp) / "document.html"
        html_file.write_text(html, encoding="utf-8")
        with sync_playwright() as p:
            browser = _launch_chromium(p)
            try:
                page = browser.new_page()
                page.goto(html_file.as_uri())
                # @font-face 로컬 폰트 로딩 완료를 보장
                page.wait_for_load_state("networkidle")
                page.evaluate("document.fonts.ready")
                page.pdf(
                    path=str(out_path),
                    format="A4",
                    print_background=True,
                    display_header_footer=True,
                    header_template=EMPTY_HEADER,
                    footer_template=FOOTER,
                    margin={
                        "top": "16mm",
                        "bottom": "18mm",
                        "left": "17mm",
                        "right": "17mm",
                    },
                )
            finally:
                browser.close()
    return out_path

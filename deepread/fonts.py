"""한글 폰트 확보 — 저장소를 가볍게 유지하기 위해 폰트는 최초 실행 시 내려받는다."""

import urllib.request
from pathlib import Path

FONT_DIR = Path(__file__).parent / "assets" / "fonts"

FONT_URLS = {
    "NotoSansKR.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/notosanskr/NotoSansKR%5Bwght%5D.ttf",
    "NotoSerifKR.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/notoserifkr/NotoSerifKR%5Bwght%5D.ttf",
    "OFL-NotoKR.txt": "https://raw.githubusercontent.com/google/fonts/main/ofl/notosanskr/OFL.txt",
}


def ensure_fonts(quiet: bool = False) -> dict[str, Path]:
    """폰트 파일 경로를 반환한다. 없으면 다운로드를 시도한다.

    다운로드에 실패하면 해당 항목을 제외하고 반환한다(시스템 폰트로 폴백).
    """
    FONT_DIR.mkdir(parents=True, exist_ok=True)
    paths: dict[str, Path] = {}
    for name, url in FONT_URLS.items():
        dest = FONT_DIR / name
        if not dest.exists() or dest.stat().st_size < 1000:
            try:
                if not quiet:
                    print(f"[deepread] 폰트 다운로드 중: {name}")
                urllib.request.urlretrieve(url, dest)
            except OSError as e:
                if not quiet:
                    print(f"[deepread] 경고: {name} 다운로드 실패 ({e}). "
                          "한글이 깨져 보이면 네트워크 연결 후 다시 실행하세요.")
                continue
        paths[name] = dest
    return paths

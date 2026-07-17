#!/usr/bin/env python3
"""deepread 실행 파일 — 더블클릭 또는 `python run_app.py`로 실행.

서버를 시작하고 기본 브라우저에서 드래그앤드롭 UI를 연다.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from deepread.web import launch  # noqa: E402

if __name__ == "__main__":
    launch()

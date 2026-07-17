#!/usr/bin/env python3
"""한글 폰트(Noto Sans/Serif KR)를 미리 내려받는다.

PDF 생성 시 자동으로도 내려받지만, 오프라인 환경을 대비해 미리 받아둘 때 사용한다.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from deepread.fonts import ensure_fonts  # noqa: E402

if __name__ == "__main__":
    paths = ensure_fonts()
    for name, path in paths.items():
        print(f"  {name}: {path} ({path.stat().st_size:,} bytes)")
    if len(paths) < 3:
        print("일부 파일을 받지 못했습니다. 네트워크 연결을 확인하세요.")
        sys.exit(1)
    print("폰트 준비 완료.")

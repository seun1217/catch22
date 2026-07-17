"""deepread 명령행 인터페이스.

사용 예:
    python -m deepread input.txt -o output.pdf --title "Catch-22" --author "Joseph Heller"
    python -m deepread input.txt -o preview.pdf --title "Catch-22" --max-paragraphs 5
    python -m deepread input.txt -o layout.pdf --title "테스트" --demo
"""

import argparse
import sys
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="deepread",
        description="영어 텍스트를 해설·주석·한국어 번역이 달린 PDF로 만든다.",
    )
    parser.add_argument("input", help="영어 텍스트 파일 (.txt, UTF-8)")
    parser.add_argument("-o", "--output", required=True, help="출력 PDF 경로")
    parser.add_argument("--title", required=True, help="작품 제목")
    parser.add_argument("--author", default=None, help="작가 이름")
    parser.add_argument(
        "--max-paragraphs", type=int, default=None,
        help="앞에서부터 N개 문단만 처리 (비용 확인용 미리보기에 유용)",
    )
    parser.add_argument(
        "--max-chunk-chars", type=int, default=4500,
        help="API 호출 1회에 담을 최대 문자 수 (기본 4500)",
    )
    parser.add_argument(
        "--skip-overview", action="store_true", help="서두 작품 해설 생략"
    )
    parser.add_argument(
        "--html-out", default=None, help="중간 산출물 HTML도 저장할 경로"
    )
    parser.add_argument(
        "--demo", action="store_true",
        help="API 호출 없이 데모 데이터로 레이아웃만 확인",
    )
    args = parser.parse_args(argv)

    input_path = Path(args.input)
    if not input_path.exists():
        print(f"오류: 입력 파일이 없습니다: {input_path}", file=sys.stderr)
        return 1
    text = input_path.read_text(encoding="utf-8")

    def progress(stage: str, done: int, total: int) -> None:
        print(f"[{done}/{total}] {stage}", flush=True)

    try:
        result = generate_with_args(text, args, progress)
    except Exception as e:  # noqa: BLE001 — CLI 최상위에서 사용자에게 보고
        print(f"오류: {e}", file=sys.stderr)
        return 1

    print(f"\n완료: {result['pdf']}")
    print(f"  문단 {result['paragraphs']}개, API 호출 {result['chunks']}회")
    if result["missing_paragraphs"]:
        print(f"  경고: 분석이 누락된 문단 번호: {result['missing_paragraphs']}")
    return 0


def generate_with_args(text: str, args: argparse.Namespace, progress) -> dict:
    from .pipeline import generate

    return generate(
        text=text,
        title=args.title,
        author=args.author,
        out_pdf=args.output,
        demo=args.demo,
        max_paragraphs=args.max_paragraphs,
        max_chunk_chars=args.max_chunk_chars,
        skip_overview=args.skip_overview,
        html_out=args.html_out,
        progress=progress,
    )


if __name__ == "__main__":
    sys.exit(main())

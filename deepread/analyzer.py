"""Claude API를 사용한 문단 분석 (번역·주석·해설 생성)."""

import re

import anthropic

from .models import Annotation, ChunkAnalysis, Overview, ParagraphAnalysis

MODEL = "claude-opus-4-8"

SYSTEM_PROMPT = """\
당신은 영문학 번역가이자 원서 읽기 지도 전문가입니다. 영어 원서를 깊이 있게 읽고 싶은
한국어 화자(고등학생~성인 학습자)를 위해, 주어진 영어 문단들을 분석해 상세한 학습 자료를
만듭니다.

각 문단에 대해 다음을 작성하세요.

1. korean_translation — 자연스럽고 정확한 한국어 번역.
   - 직역투를 피하되 원문의 문장 구조가 학습에 중요한 경우 그 결을 살립니다.
   - 원문의 어조(반어, 유머, 냉소, 격식 등)를 번역에서도 유지합니다.

2. annotations — close reading 주석. 실제로 어려운 것만 골라 문단당 보통 3~8개.
   - phrase: 반드시 해당 문단에서 철자 그대로 발췌한 연속된 표현이어야 합니다
     (대소문자·구두점까지 원문과 동일하게). 하이라이트 표시에 그대로 사용됩니다.
   - meaning: 이 문맥에서의 의미를 한국어로 간결하게.
   - note: 필요할 때만 — 뉘앙스, 어원, 이중의미, 말장난, 문법 구조 분석, 문화적·역사적
     배경 등 사전만으로는 알 수 없는 내용.
   - category: vocab(어휘) / idiom(숙어·관용구) / grammar(문법·구문) /
     allusion(인유·암시) / style(문체·수사) / culture(문화·배경지식) 중 하나.

3. commentary — 문단 단위 해설 (한국어).
   - 서사적 기능, 아이러니, 복선, 인물 심리, 구조적 장치 등을 짚어줍니다.
   - 단순 전개 문단이라 해설할 것이 없으면 생략해도 됩니다(null).

일반 원칙:
- index는 입력에 표시된 문단 번호를 그대로 사용합니다. 모든 문단을 빠짐없이 다룹니다.
- 학습자를 존중하는 설명체 문장을 사용하고, 불필요한 감탄이나 사족은 넣지 않습니다.
- 확실하지 않은 배경지식은 단정하지 말고 "~로 읽을 수 있다" 수준으로 표현합니다.
"""

OVERVIEW_SYSTEM = """\
당신은 영문학 해설가입니다. 주어진 영어 텍스트(전체 또는 발췌)를 읽고, 한국어 학습자가
본문을 읽기 전에 알아두면 좋은 서두 해설을 작성합니다. 아는 작품이라면 작가와 작품에
대한 정확한 배경지식을 활용하고, 모르는 텍스트라면 텍스트 자체에서 읽어낼 수 있는 것만
말합니다. 과장 없이, 읽기에 실질적으로 도움이 되는 내용만 담습니다.
"""


class ClaudeAnalyzer:
    """Claude API 기반 분석기."""

    def __init__(
        self,
        model: str = MODEL,
        client: anthropic.Anthropic | None = None,
        api_key: str | None = None,
    ):
        self.model = model
        # api_key가 None이면 SDK가 ANTHROPIC_API_KEY 등 환경 자격증명을 사용한다.
        self.client = client or anthropic.Anthropic(api_key=api_key)

    def _system_blocks(self, prompt: str) -> list[dict]:
        return [{"type": "text", "text": prompt, "cache_control": {"type": "ephemeral"}}]

    def analyze_chunk(
        self,
        chunk: list[tuple[int, str]],
        title: str,
        author: str | None = None,
        total_paragraphs: int | None = None,
    ) -> ChunkAnalysis:
        work = f"『{title}』" + (f" ({author})" if author else "")
        header = f"분석 대상 작품: {work}"
        if total_paragraphs:
            first, last = chunk[0][0], chunk[-1][0]
            header += f"\n전체 {total_paragraphs}개 문단 중 {first}–{last}번 문단입니다."
        body = "\n\n".join(f"[문단 {idx}]\n{text}" for idx, text in chunk)
        user_message = (
            f"{header}\n\n아래 문단들을 각각 분석해 주세요.\n\n{body}"
        )

        response = self.client.messages.parse(
            model=self.model,
            max_tokens=16000,
            thinking={"type": "adaptive"},
            system=self._system_blocks(SYSTEM_PROMPT),
            messages=[{"role": "user", "content": user_message}],
            output_format=ChunkAnalysis,
        )
        if response.stop_reason == "max_tokens":
            raise RuntimeError(
                "모델 출력이 max_tokens 한도에서 잘렸습니다. "
                "청크 크기(--max-chunk-chars)를 줄여서 다시 시도하세요."
            )
        result = response.parsed_output
        if result is None:
            raise RuntimeError("모델 응답을 구조화된 결과로 해석하지 못했습니다.")
        return result

    def overview(self, text: str, title: str, author: str | None = None) -> Overview:
        excerpt = text[:12000]
        work = f"『{title}』" + (f" ({author})" if author else "")
        user_message = (
            f"작품: {work}\n\n다음 텍스트에 대한 서두 해설을 작성해 주세요."
            f"\n\n---\n{excerpt}\n---"
        )
        response = self.client.messages.parse(
            model=self.model,
            max_tokens=8000,
            thinking={"type": "adaptive"},
            system=self._system_blocks(OVERVIEW_SYSTEM),
            messages=[{"role": "user", "content": user_message}],
            output_format=Overview,
        )
        result = response.parsed_output
        if result is None:
            raise RuntimeError("서두 해설 생성에 실패했습니다.")
        return result


class DemoAnalyzer:
    """API 키 없이 파이프라인과 PDF 레이아웃을 확인하기 위한 데모 분석기."""

    def analyze_chunk(
        self,
        chunk: list[tuple[int, str]],
        title: str,
        author: str | None = None,
        total_paragraphs: int | None = None,
    ) -> ChunkAnalysis:
        paragraphs = []
        for idx, text in chunk:
            words = re.findall(r"[A-Za-z][A-Za-z'-]{7,}", text)
            annotations = [
                Annotation(
                    phrase=w,
                    meaning=f"(데모) '{w}'의 문맥상 의미가 여기에 표시됩니다.",
                    note="(데모) 뉘앙스·어원·배경지식 등 심화 해설이 여기에 표시됩니다."
                    if i % 2 == 0
                    else None,
                    category=["vocab", "idiom", "grammar", "style"][i % 4],
                )
                for i, w in enumerate(dict.fromkeys(words))  # 중복 제거, 순서 유지
            ][:4]
            paragraphs.append(
                ParagraphAnalysis(
                    index=idx,
                    korean_translation=(
                        "(데모 번역) 실제 실행에서는 이 자리에 문단 전체의 자연스러운 "
                        "한국어 번역이 들어갑니다. 원문 첫 부분: "
                        f"“{text[:70]}…”"
                    ),
                    commentary=(
                        "(데모 해설) 실제 실행에서는 이 문단의 서사적 기능, 아이러니, "
                        "복선 등에 대한 close reading 해설이 들어갑니다."
                        if idx % 2 == 1
                        else None
                    ),
                    annotations=annotations,
                )
            )
        return ChunkAnalysis(paragraphs=paragraphs)

    def overview(self, text: str, title: str, author: str | None = None) -> Overview:
        return Overview(
            introduction=(
                "(데모) 실제 실행에서는 작품과 작가에 대한 소개, 이 발췌문의 위치와 "
                "의미 등 본문을 읽기 전에 알아두면 좋은 서두 해설이 여기에 들어갑니다."
            ),
            themes=["데모 주제 1", "데모 주제 2"],
            style_and_context=(
                "(데모) 실제 실행에서는 문체적 특징과 시대적·문화적 맥락 해설이 "
                "여기에 들어갑니다."
            ),
        )

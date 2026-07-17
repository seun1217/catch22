"""분석 결과의 구조화된 데이터 모델 (Claude structured outputs 스키마로도 사용)."""

from typing import Literal, Optional

from pydantic import BaseModel


class Annotation(BaseModel):
    """원문 속 어려운 표현 하나에 대한 close reading 주석."""

    phrase: str  # 문단에서 그대로 발췌한 표현 (하이라이트 매칭에 사용)
    meaning: str  # 이 문맥에서의 의미 (한국어)
    note: Optional[str] = None  # 뉘앙스·문체·이중의미·배경지식 등 심화 해설 (한국어)
    category: Literal["vocab", "idiom", "grammar", "allusion", "style", "culture"]


class ParagraphAnalysis(BaseModel):
    index: int  # 입력에서 부여한 문단 번호와 일치해야 함
    korean_translation: str
    commentary: Optional[str] = None  # 문단 단위 해설. 해설거리가 없으면 생략
    annotations: list[Annotation]


class ChunkAnalysis(BaseModel):
    paragraphs: list[ParagraphAnalysis]


class Overview(BaseModel):
    """작품 전체에 대한 서두 해설."""

    introduction: str  # 작품·발췌문 소개 (한국어, 여러 문단 가능)
    themes: list[str]  # 핵심 주제 키워드
    style_and_context: str  # 문체적 특징과 시대적·문화적 맥락


class AnalyzedParagraph(BaseModel):
    """원문과 분석 결과를 합친 렌더링용 단위."""

    index: int
    english: str
    analysis: ParagraphAnalysis


class AnalyzedDocument(BaseModel):
    title: str
    author: Optional[str] = None
    overview: Optional[Overview] = None
    paragraphs: list[AnalyzedParagraph]

FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# 의존성 + Chromium(렌더링용)을 먼저 설치해 레이어 캐시를 살린다
COPY requirements.txt .
RUN pip install -r requirements.txt \
    && playwright install --with-deps chromium

COPY . .

# 한글 폰트를 빌드 시점에 받아 두어 런타임 네트워크 의존을 없앤다
RUN python scripts/fetch_fonts.py

ENV PORT=8000
EXPOSE 8000

CMD ["sh", "-c", "uvicorn deepread.web:app --host 0.0.0.0 --port ${PORT}"]

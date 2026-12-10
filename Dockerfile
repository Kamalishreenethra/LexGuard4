FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 LEXGUARD_DB=/data/audit.sqlite3
WORKDIR /app
COPY requirements.txt requirements-model.txt ./
ARG WITH_TRANSFORMER=0
RUN pip install --no-cache-dir -r requirements.txt && if [ "$WITH_TRANSFORMER" = "1" ]; then pip install --no-cache-dir -r requirements-model.txt; fi
RUN useradd -m -u 10001 lexguard && mkdir /data && chown lexguard:lexguard /data
COPY app ./app
COPY research ./research
USER lexguard
EXPOSE 7860
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:7860/healthz',timeout=3)"
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","7860","--workers","1","--no-proxy-headers","--no-access-log"]

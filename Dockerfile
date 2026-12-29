FROM python:3.11-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 \
    REVIEWMIND_DATABASE_URL=sqlite:////var/lib/reviewmind/history.db \
    HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_HOME=/tmp/reviewmind-hf
WORKDIR /app
RUN useradd --uid 10001 --create-home reviewer \
    && mkdir -p /app/private /var/lib/reviewmind \
    && chown reviewer:reviewer /var/lib/reviewmind
COPY requirements*.txt ./
RUN pip install --no-cache-dir "gunicorn>=23,<26"
EXPOSE 8765
HEALTHCHECK --interval=10s --timeout=4s --start-period=15s --retries=5 \
    CMD ["python","-c","from urllib.request import urlopen; urlopen('http://127.0.0.1:8765/healthz',timeout=3).close()"]
CMD ["gunicorn","--bind","0.0.0.0:8765","--workers","1","--threads","4","--timeout","120","server:create_app()"]

FROM base AS light-deps
RUN pip install --no-cache-dir -r requirements-demo.txt && pip check

FROM base AS cpu-deps
RUN pip install --no-cache-dir torch==2.5.1 --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir -r requirements-v3.txt && pip check

FROM scratch AS source
COPY server.py build.py *.html *.css *.js sample.csv /
COPY ml/*.py /ml/
COPY docs/demo.html docs/dialogue.json /docs/

FROM cpu-deps AS cpu
COPY --from=source / /app/
USER reviewer

FROM light-deps AS demo
COPY --from=source / /app/
USER reviewer

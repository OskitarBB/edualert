FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
RUN useradd --create-home --uid 10001 edualert
COPY --chown=edualert:edualert app.py analysis.py recommendations.py datos_ejemplo.csv ./
COPY --chown=edualert:edualert .streamlit/config.toml .streamlit/config.toml
USER edualert

FROM base AS test
COPY --chown=edualert:edualert test_analysis.py test_app.py test_recommendations.py ./
RUN python -m unittest discover -v

FROM base AS runtime
EXPOSE 8501
HEALTHCHECK --interval=10s --timeout=5s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health', timeout=3)"
CMD ["python", "-m", "streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true", "--browser.gatherUsageStats=false"]

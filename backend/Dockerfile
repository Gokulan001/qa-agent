FROM python:3.15-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright \
    APP_ENV=production

WORKDIR /app

# Dependencies first: this layer is rebuilt only when the requirements change, not on every code change.
# The Chromium that Playwright drives (and the system libraries it needs) is installed here, headless only.
COPY requirements.txt constraints.txt ./
RUN pip install -r requirements.txt -c constraints.txt \
    && playwright install --with-deps --only-shell chromium \
    && rm -rf /var/lib/apt/lists/*

# Run as a normal user, not root
RUN useradd --create-home --uid 10001 qa && chown qa /app
COPY --chown=qa app ./app
USER qa

# The git commit this image was built from. /health reports it, so a deploy can check that the new version is the one running.
ARG GIT_SHA=dev
ENV GIT_SHA=$GIT_SHA

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=90s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4)"

# ONE worker, on purpose: live runs, streams and retry guards live in this process's memory, so several workers
# (or several containers) would not see each other's runs. See "Running more than one instance" in the README.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

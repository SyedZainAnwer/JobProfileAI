FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    FLASK_APP=run.py

WORKDIR /app
RUN useradd --create-home --uid 1000 app

# INSTALL_ML=true adds sentence-transformers with CPU-only PyTorch (used by the scheduler worker).
ARG INSTALL_ML=false
COPY requirements.txt requirements-ml.txt ./
RUN pip install -r requirements.txt \
    && if [ "$INSTALL_ML" = "true" ]; then \
         pip install torch --index-url https://download.pytorch.org/whl/cpu && pip install -r requirements-ml.txt; \
       fi
RUN mkdir -p /data && chown app:app /data

COPY --chown=app:app . .
USER app

EXPOSE 5001
CMD ["gunicorn", "--bind", "0.0.0.0:5001", "--workers", "2", "--timeout", "200", "run:app"]

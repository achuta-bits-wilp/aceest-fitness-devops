FROM python:3.11-slim AS base

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV ACEEST_DATABASE=/var/lib/aceest/fitness.db

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

RUN groupadd --gid 10001 aceest && useradd --uid 10001 --gid 10001 --no-create-home aceest \
    && install -d -o 10001 -g 10001 /var/lib/aceest /tmp/results
COPY app.py ACEest_Fitness.py ./

FROM base AS test
COPY requirements-dev.txt .coveragerc ./
RUN pip install --no-cache-dir -r requirements-dev.txt
COPY tests/ tests/
USER 10001:10001
ENV COVERAGE_FILE=/tmp/results/.coverage
CMD ["python", "-m", "pytest", "-q", "-o", "cache_dir=/tmp/pytest-cache", "--junitxml=/tmp/results/test-results.xml", "--cov", "--cov-report=xml:/tmp/results/coverage.xml"]

FROM base AS runtime
ARG ACEEST_VERSION=development
ARG ACEEST_REVISION=local
LABEL org.opencontainers.image.version=$ACEEST_VERSION \
      org.opencontainers.image.revision=$ACEEST_REVISION
ENV ACEEST_VERSION=$ACEEST_VERSION \
    ACEEST_REVISION=$ACEEST_REVISION
USER 10001:10001
EXPOSE 5000
CMD ["waitress-serve", "--listen=0.0.0.0:5000", "--call", "app:create_app"]

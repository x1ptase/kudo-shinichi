# Build from the local source tree:
#   docker build -t shinichi:latest .
#   docker run --rm shinichi:latest user123
# To keep output files, mount a folder:
#   docker run --rm -v "$PWD:/shinichi" shinichi:latest user123 --csv

FROM python:3.12-slim-bookworm

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    SHINICHI_ENV=docker

WORKDIR /src
COPY pyproject.toml LICENSE ./
COPY docs/pypi.md docs/pypi.md
COPY shinichi_project ./shinichi_project

RUN pip install . \
    && rm -rf /src \
    && useradd --create-home --uid 1000 shinichi \
    && mkdir /shinichi \
    && chown shinichi:shinichi /shinichi

LABEL org.opencontainers.image.title="Shinichi" \
      org.opencontainers.image.description="Check whether a username is taken across hundreds of websites"

USER shinichi
WORKDIR /shinichi

ENTRYPOINT ["shinichi"]

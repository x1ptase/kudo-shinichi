# Build from the local source tree:
#   docker build -t shinichi:latest .
#   docker run -it --rm shinichi:latest user123

FROM python:3.12-slim-bullseye

WORKDIR /src
COPY pyproject.toml ./
COPY docs/pyproject/README.md docs/pyproject/README.md
COPY shinichi_project ./shinichi_project

RUN pip3 install --no-cache-dir --upgrade pip \
    && pip3 install --no-cache-dir .

ENV SHINICHI_ENV=docker

LABEL org.label-schema.name="Shinichi"

WORKDIR /shinichi

ENTRYPOINT ["shinichi"]

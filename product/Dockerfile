# syntax=docker/dockerfile:1

# The HW3 product backend. One image runs every backend role; the stack picks the
# role with its command: the user API (default), the agent, the Milestone 1 API and
# the migrations. Build from the repository root:
#   docker build -f product/Dockerfile -t product .

FROM python:3.14-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /usr/local/bin/uv
RUN apt-get update \
 && apt-get install -y --no-install-recommends git \
 && rm -rf /var/lib/apt/lists/*

ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never
# The product installs our storage service from the repository root (path ".."),
# so the context holds both; Dockerfile.dockerignore keeps everything else out.
WORKDIR /src
COPY . .
WORKDIR /src/product
RUN uv sync --locked --no-editable --no-dev

FROM python:3.14-slim
RUN useradd --system --uid 10001 --no-create-home app
COPY --from=build /opt/venv /opt/venv
ENV PATH=/opt/venv/bin:$PATH \
    PYTHONUNBUFFERED=1
USER app
EXPOSE 8000

CMD ["uvicorn", "meeting_prep.api.user_api:create_user_app", "--factory", \
     "--host", "0.0.0.0", "--port", "8000", \
     "--proxy-headers", "--forwarded-allow-ips=*", "--no-access-log"]

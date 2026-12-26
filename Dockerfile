ARG PYTHON_VERSION=3.14
ARG APP_VERSION=3.X.X

# Stage 1: Dependency resolution
FROM astral/uv:python${PYTHON_VERSION}-bookworm-slim AS uv
WORKDIR /swi
COPY pyproject.toml uv.lock ./
# Export the locked, hashed set: the image installs exactly what uv.lock pins.
RUN uv export --frozen --no-dev --no-emit-project -o requirements.txt

# Stage 2: Build
FROM python:${PYTHON_VERSION}-slim AS builder
WORKDIR /swi
COPY --from=uv /swi/requirements.txt .
RUN pip install --no-cache-dir --require-hashes -r requirements.txt

# Stage 3: Runtime, on the shared cron base image (swi-cron-base). It provides the unprivileged
# swi user (uid/gid 9001, shared with the other SWI images that use the same volumes), /swi, the
# run lock, the entrypoint and the healthcheck; see https://github.com/svalbard-watch/swi-cron-base
# Its tag must match the Python version of the builder stage above.
FROM ghcr.io/svalbard-watch/swi-cron-base:1.0.3-py3.14
ARG PYTHON_VERSION

# Git (for the station configuration) needs root; the base image ends with USER swi.
# The upgrade picks up Debian security fixes newer than the base image.
USER root
RUN apt-get update && \
    apt-get upgrade -y --no-install-recommends && \
    apt-get install -y --no-install-recommends git && \
    rm -rf /var/lib/apt/lists/*

# Copy only necessary files from the builder stage
COPY --from=builder /usr/local/lib/python${PYTHON_VERSION}/site-packages /usr/local/lib/python${PYTHON_VERSION}/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin
# The job never installs packages at runtime: remove the pip, setuptools and wheel that came with
# the builder's site-packages (and pip's vendored copies of urllib3, msgpack, certifi, ...), so
# they are neither exposed nor flagged by image scanners. The base image has none of them.
RUN python -m pip uninstall -y pip setuptools wheel 2>/dev/null || true

# prepare-config.sh clones the station configuration into ./config and copies it into
# ./data/__swi-config__, and the job writes into two volumes. With a tmpfs on those two folders and
# on /tmp, the container runs with a read-only root filesystem. Create the mount points owned by the job user: an empty named volume inherits the
# ownership of the directory it is mounted on, so a fresh volume is writable without any
# runtime chown.
RUN mkdir -p /swi/data/historical /swi/data/realtime \
    && chown -R swi:swi /swi/data

# Copy the current directory to /swi (the code stays owned by root: the job can create
# files here, not edit its own code)
COPY . .

# run-cron (from the base image) first refreshes the station configuration, then runs the job,
# one run at a time.
ENV SWI_CRON_PRE_COMMAND="bash /swi/prepare-config.sh" \
    SWI_CRON_COMMAND="python3 /swi/main.py"

USER swi

# Image of the tools and scheduler services: loads the data, installs the
# Appsmith application, backs up the database, writes the monthly reports and
# runs the scheduled jobs, without installing Python on the host. See
# docs/deploiement.md.
FROM astral/uv:0.13.12-python3.15-trixie-slim

# PostgreSQL client tools (pg_dump, pg_restore), from the PostgreSQL
# repository: pg_dump must be at least as recent as the server.
# Pango, HarfBuzz and the Inter font: text layout of the PDF reports
# (WeasyPrint).
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && install -d /usr/share/postgresql-common/pgdg \
    && curl -fsSL -o /usr/share/postgresql-common/pgdg/apt.postgresql.org.asc \
        https://www.postgresql.org/media/keys/ACCC4CF8.asc \
    && echo "deb [signed-by=/usr/share/postgresql-common/pgdg/apt.postgresql.org.asc] https://apt.postgresql.org/pub/repos/apt trixie-pgdg main" \
        > /etc/apt/sources.list.d/pgdg.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends postgresql-client-18 \
        libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 fonts-inter \
    && rm -rf /var/lib/apt/lists/*

# Supercronic: cron for containers, runs the jobs listed in scheduler/crontab.
ARG SUPERCRONIC_VERSION=v0.2.52
ARG TARGETARCH=amd64
RUN case "$TARGETARCH" in \
        amd64) sha256=e618162b8c48b42027460defcfebf68349011c99c65e263a9965623a035be48f ;; \
        arm64) sha256=24b5a952bd025cb4d49f900b9c68e3d7c525e155296b08457cb9bc6514be2a1d ;; \
        *) echo "unsupported architecture: $TARGETARCH" && exit 1 ;; \
    esac \
    && curl -fsSL -o /usr/local/bin/supercronic \
        "https://github.com/aptible/supercronic/releases/download/${SUPERCRONIC_VERSION}/supercronic-linux-${TARGETARCH}" \
    && echo "${sha256}  /usr/local/bin/supercronic" | sha256sum -c - \
    && chmod +x /usr/local/bin/supercronic

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy

COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project

COPY src ./src
COPY db ./db
COPY appsmith ./appsmith
COPY scheduler ./scheduler
RUN uv sync --frozen --no-dev

ENV PATH="/app/.venv/bin:$PATH"
CMD ["demo-reprise-donnees"]

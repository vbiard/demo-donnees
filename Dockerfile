# Image used to load the data and install the Appsmith application on a server,
# without installing Python on the host. See docs/deploiement.md.
FROM astral/uv:0.13.12-python3.15-trixie-slim

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy

COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project

COPY src ./src
COPY db ./db
COPY appsmith ./appsmith
RUN uv sync --frozen --no-dev

ENV PATH="/app/.venv/bin:$PATH"
CMD ["demo-reprise-donnees"]

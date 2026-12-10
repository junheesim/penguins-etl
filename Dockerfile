FROM python:3.13-slim
LABEL org.opencontainers.image.title="penguins-etl" \
    org.opencontainers.image.description="ETL pipeline that summarizes Palmer Penguins body mass by species and island" \
    org.opencontainers.image.source="https://github.com/junheesim/penguins-etl"
COPY --from=ghcr.io/astral-sh/uv:0.12.18 /uv /bin/uv
RUN useradd --create-home app
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project --no-cache
COPY src/ ./src/
COPY tests/ ./tests/
ENV PATH=/app/.venv/bin:${PATH} PYTHONPATH=/app/src
USER app
ENTRYPOINT ["python", "-m", "penguins_etl.pipeline"]
CMD ["--input", "data/penguins.csv", "--output", "output/mass_by_species_island.csv"]

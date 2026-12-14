FROM python:3.13-slim
COPY --from=ghcr.io/astral-sh/uv:0.9.26 /uv /usr/local/bin/uv
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project
COPY main.py wardrobe.py artwork.py comfy.py ./
COPY display ./display
ENV BIND=0.0.0.0 PYTHONUNBUFFERED=1
CMD ["/app/.venv/bin/python", "main.py"]

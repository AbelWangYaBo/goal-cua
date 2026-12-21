FROM ghcr.io/astral-sh/uv:0.12.1-python3.13-bookworm-slim
WORKDIR /app
RUN uv pip install --system --no-cache fastapi==0.168.3 uvicorn==0.58.0 cryptography==51.0.1
COPY src/goalcua /app/goalcua
ENV PYTHONPATH=/app
RUN useradd --create-home --uid 10001 goalcua && mkdir -p /data && chown goalcua:goalcua /data && chmod 700 /data
USER goalcua
EXPOSE 8080
CMD ["uvicorn", "goalcua.transparency_server:create_app", "--factory", "--host", "0.0.0.0", "--port", "8080"]

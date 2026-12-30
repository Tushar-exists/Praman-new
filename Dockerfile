FROM node:24-slim AS site
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web .
RUN npm run build

FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.11 /uv /bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project --no-cache
COPY praman praman
COPY --from=site /web/dist web/dist

# Documents and models live in one volume, so a new container keeps them.
RUN useradd --create-home praman && mkdir /data && chown praman /data
USER praman
ENV PRAMAN_HOST=0.0.0.0 PRAMAN_DATA=/data HF_HOME=/data/models PATH=/app/.venv/bin:$PATH
VOLUME /data
EXPOSE 8000
CMD ["python", "-m", "praman"]

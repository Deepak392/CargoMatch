# syntax=docker/dockerfile:1
FROM node:22-bookworm-slim AS frontend
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/next-env.d.ts frontend/postcss.config.js frontend/tailwind.config.ts frontend/tsconfig.json ./
COPY frontend/app ./app
COPY frontend/components ./components
COPY frontend/lib ./lib
COPY frontend/public ./public
ENV NEXT_PUBLIC_API_URL=/ NEXT_PUBLIC_PUBLIC_DEMO=1 NEXT_PUBLIC_HOSTED_ADMIN=1 NEXT_TELEMETRY_DISABLED=1
RUN printf 'export default { output: "standalone" };\n' > next.config.mjs && npm run build

FROM caddy:2.11.2-alpine AS gateway

FROM python:3.12-slim-bookworm
WORKDIR /app
COPY backend/requirements.txt backend/requirements-push.txt ./
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install --prefer-binary --timeout 20 --retries 5 -r requirements.txt -r requirements-push.txt
COPY backend/app ./app
COPY backend/alembic.ini ./
COPY data/reference ./data/reference
COPY data/processed/providers ./data/processed/providers
COPY data/sources.json ./data/sources.json
COPY --from=frontend /usr/local/bin/node /usr/local/bin/node
COPY --from=frontend /web/.next/standalone ./web
COPY --from=frontend /web/.next/static ./web/.next/static
COPY --from=frontend /web/public ./web/public
COPY --from=gateway /usr/bin/caddy /usr/local/bin/caddy
COPY deploy/public-demo.Caddyfile deploy/start-cloud-demo.sh ./deploy/
# Render uses an unprivileged port and rejects the upstream binary's file capability.
RUN install -m 0755 /usr/local/bin/caddy /tmp/caddy \
    && mv -f /tmp/caddy /usr/local/bin/caddy \
    && useradd --create-home cargo && chown -R cargo:cargo /app/web
USER cargo
ENV PYTHONUNBUFFERED=1 NEXT_TELEMETRY_DISABLED=1 CARGOMATCH_EMBEDDER=hashing NEO4J_URI="" CARGOMATCH_HOSTED_ADMIN=1 \
    CARGOMATCH_API_UPSTREAM=127.0.0.1:8000 CARGOMATCH_WEB_UPSTREAM=127.0.0.1:3000
EXPOSE 8080
CMD ["bash", "/app/deploy/start-cloud-demo.sh"]

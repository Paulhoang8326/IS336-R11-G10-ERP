# Portal khách hàng: một image chạy Nest (backend), Nest phục vụ luôn bản build của frontend. Build từ thư mục portal/:
#   docker build -t is336-portal portal
ARG NODE_IMAGE=node:24-alpine

# 1. Build frontend React (portal/frontend) ra frontend/dist.
FROM ${NODE_IMAGE} AS frontend
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# 2. Build backend NestJS (portal/backend), bỏ devDependencies.
FROM ${NODE_IMAGE} AS backend
WORKDIR /backend
COPY backend/package.json backend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY backend/ ./
RUN npm run build && npm prune --omit=dev

# 3. Image chạy: chỉ node_modules production, dist của backend và file tĩnh của frontend.
FROM ${NODE_IMAGE} AS runtime
ENV NODE_ENV=production \
    PORT=3000 \
    WEB_DIST=/app/public
WORKDIR /app
COPY --from=backend --chown=node:node /backend/package.json ./
COPY --from=backend --chown=node:node /backend/node_modules ./node_modules
COPY --from=backend --chown=node:node /backend/dist ./dist
COPY --from=frontend --chown=node:node /frontend/dist ./public
USER node
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD wget -qO- "http://127.0.0.1:${PORT}/api/health" >/dev/null || exit 1
CMD ["node", "dist/main.js"]

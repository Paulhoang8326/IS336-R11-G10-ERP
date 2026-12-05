# Portal khách hàng: một image chạy Nest, Nest phục vụ luôn bản build của web. Build từ thư mục portal/:
#   docker build -t is336-portal portal
ARG NODE_IMAGE=node:24-alpine

# 1. Build giao diện React (portal/web) ra web/dist.
FROM ${NODE_IMAGE} AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

# 2. Build API NestJS (portal/api), bỏ devDependencies.
FROM ${NODE_IMAGE} AS api
WORKDIR /api
COPY api/package.json api/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY api/ ./
RUN npm run build && npm prune --omit=dev

# 3. Image chạy: chỉ node_modules production, dist của API và file tĩnh của web.
FROM ${NODE_IMAGE} AS runtime
ENV NODE_ENV=production \
    PORT=3000 \
    WEB_DIST=/app/public
WORKDIR /app
COPY --from=api --chown=node:node /api/package.json ./
COPY --from=api --chown=node:node /api/node_modules ./node_modules
COPY --from=api --chown=node:node /api/dist ./dist
COPY --from=web --chown=node:node /web/dist ./public
USER node
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD wget -qO- "http://127.0.0.1:${PORT}/api/health" >/dev/null || exit 1
CMD ["node", "dist/main.js"]

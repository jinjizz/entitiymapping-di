# PropDocs public listings site: React SPA built with Vite, served by nginx.
# Build context is the repository root (needs the npm workspace lockfile and packages/shared):
#   docker build -f services/website/Dockerfile .
FROM node:22-alpine AS build
WORKDIR /repo

COPY package.json package-lock.json ./
COPY packages/shared/package.json packages/shared/
COPY services/website/package.json services/website/
COPY services/admin/package.json services/admin/
RUN npm ci --no-audit --no-fund

ARG VITE_WEBSITE_URL=""
ENV VITE_WEBSITE_URL=${VITE_WEBSITE_URL}
COPY packages/shared packages/shared
COPY services/website services/website
RUN npm run build -w @propdocs/website

FROM nginx:1.27-alpine
RUN rm /etc/nginx/conf.d/default.conf
COPY deploy/nginx/security-headers.conf /etc/nginx/snippets/security-headers.conf
COPY services/website/nginx.conf /etc/nginx/conf.d/website.conf
COPY --from=build /repo/services/website/dist /usr/share/nginx/html
HEALTHCHECK --interval=15s --timeout=3s --retries=5 CMD wget -qO- http://127.0.0.1/healthz || exit 1

# PropDocs public listings site: React SPA built with Vite, served by nginx.
# Build context is the repository root (needs the npm workspace lockfile and packages/shared):
#   docker build -f services/website/Dockerfile .
# The result is plain files, so it is built once, on whatever processor builds, for every processor.
FROM --platform=$BUILDPLATFORM node:26-alpine AS build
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

# Runs as an ordinary user, so it listens on 8080. Where the backend is comes from API_UPSTREAM; the container's own DNS
# server is read at start, which makes the same image work in Compose and in Kubernetes.
FROM nginxinc/nginx-unprivileged:1.31-alpine
USER root
# The base image is rebuilt less often than Alpine fixes weaknesses.
RUN apk upgrade --no-cache && rm /etc/nginx/conf.d/default.conf
USER 101
ENV API_UPSTREAM=backend:8000 NGINX_ENTRYPOINT_LOCAL_RESOLVERS=1 NGINX_ENVSUBST_FILTER=^(API_UPSTREAM|NGINX_LOCAL_RESOLVERS)$
COPY deploy/nginx/security-headers.conf /etc/nginx/snippets/security-headers.conf
COPY services/website/nginx.conf /etc/nginx/templates/website.conf.template
COPY --from=build /repo/services/website/dist /usr/share/nginx/html
EXPOSE 8080
HEALTHCHECK --interval=15s --timeout=3s --retries=5 CMD wget -qO- http://127.0.0.1:8080/healthz || exit 1

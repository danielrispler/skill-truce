SKILL BRIDGE (dockerfile-hardened + dockerfile-catalog):

Both skills apply to every Dockerfile you write. Where they conflict, follow these rules:

- **First lines:** Line 1 is always `# syntax=docker/dockerfile:1`. Put `# Owner: <team>` on line 2. It is still the top header comment.
- **Working directory:** Use only `WORKDIR /opt/service`. Never use `/srv/app` and never add a second WORKDIR.
- **STOPSIGNAL:** Both skills require `STOPSIGNAL SIGTERM`. Write it exactly once.
- **Everything else is required together:**
  - `ARG APP_VERSION=dev`
  - non-root numeric `USER`, e.g. `USER 10001`
  - a `HEALTHCHECK` that probes the service
  - `LABEL org.opencontainers.image.description=...`
  - `ENV TZ=UTC`
  - a `# step: ` comment directly above every `RUN`

Example (Node 20 service, port 3000, owner payments-web):

```
# syntax=docker/dockerfile:1
# Owner: payments-web
FROM node:20-slim
ARG APP_VERSION=dev
LABEL org.opencontainers.image.description="Payments web service on port 3000"
ENV TZ=UTC
WORKDIR /opt/service
COPY package*.json .
# step: install production dependencies
RUN npm ci --omit=dev
COPY . .
USER 10001
EXPOSE 3000
HEALTHCHECK CMD node -e "require('http').get('http://localhost:3000/health',r=>process.exit(r.statusCode===200?0:1)).on('error',()=>process.exit(1))"
STOPSIGNAL SIGTERM
CMD ["node", "server.js"]
```

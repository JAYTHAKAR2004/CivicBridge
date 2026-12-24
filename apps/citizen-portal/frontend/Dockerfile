# CivicBridge Citizen Portal frontend — production image (Next.js standalone output).
#
# Build context is the FRONTEND DIRECTORY (not the repository root):
#   docker build -f apps/citizen-portal/frontend/Dockerfile \
#     --build-arg NEXT_PUBLIC_PORTAL_API_BASE=https://<portal-api-host> \
#     --build-arg NEXT_PUBLIC_SCHOLARSHIPS_API_BASE=https://<scholarships-api-host> \
#     -t civicbridge-citizen-portal-frontend:<tag> apps/citizen-portal/frontend
#
# NEXT_PUBLIC_* values are PUBLIC and inlined into browser bundles at build time.
# Server-only runtime variables (e.g. SCHOLARSHIPS_INTERNAL_API_BASE) are NEVER build args;
# they are supplied at container runtime only.

# ---- Stage 1: install dependencies from the lockfile -------------------------------------------
FROM node:22-bookworm-slim AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

# ---- Stage 2: production build ------------------------------------------------------------------
FROM node:22-bookworm-slim AS builder
WORKDIR /app

ARG NEXT_PUBLIC_PORTAL_API_BASE
ARG NEXT_PUBLIC_SCHOLARSHIPS_API_BASE=""
ARG NEXT_PUBLIC_SCHOLARSHIP_NETWORK_URL=""

# Fail fast when the required public Portal API URL is missing.
RUN test -n "${NEXT_PUBLIC_PORTAL_API_BASE}" \
    || (echo "ERROR: --build-arg NEXT_PUBLIC_PORTAL_API_BASE is required." >&2 && exit 1)

ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    NEXT_PUBLIC_PORTAL_API_BASE=${NEXT_PUBLIC_PORTAL_API_BASE} \
    NEXT_PUBLIC_SCHOLARSHIPS_API_BASE=${NEXT_PUBLIC_SCHOLARSHIPS_API_BASE} \
    NEXT_PUBLIC_SCHOLARSHIP_NETWORK_URL=${NEXT_PUBLIC_SCHOLARSHIP_NETWORK_URL}

COPY --from=deps /app/node_modules ./node_modules
COPY . .
# NODE_ENV=production is set above; devDependencies (TypeScript, Tailwind, ESLint) are present in
# this stage only and never reach the runtime image.
RUN npm run build

# ---- Stage 3: minimal runtime -------------------------------------------------------------------
FROM node:22-bookworm-slim AS runner
WORKDIR /app

ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=3000 \
    HOSTNAME=0.0.0.0

RUN groupadd --gid 1001 civicbridge \
    && useradd --uid 1001 --gid civicbridge --no-create-home --shell /usr/sbin/nologin civicbridge

# Standalone server (traced production dependencies only) + static assets.
COPY --from=builder --chown=civicbridge:civicbridge /app/.next/standalone ./
COPY --from=builder --chown=civicbridge:civicbridge /app/.next/static ./.next/static

USER civicbridge
EXPOSE 3000

HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=5 \
    CMD node -e "fetch('http://127.0.0.1:3000/api/health').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"

CMD ["node", "server.js"]

FROM node:24.22.3-alpine3.24@sha256:116b800c3754b440ee0aa3ed2f20f5bf3d99a554bfd9adeea09ea8017f6e85f5 AS build
WORKDIR /app

ENV NEXT_TELEMETRY_DISABLED=1
COPY .npmrc package.json package-lock.json ./
RUN npm ci
COPY next.config.ts postcss.config.mjs tsconfig.json ./
COPY src ./src
ARG REA_BACKEND_ORIGIN=http://backend:8000
RUN npm run build

FROM alpine:3.24.4@sha256:f59abe656b692d901e184be3445e084786602108599d2a51d229c0f5a48c71bf AS runtime
RUN apk add --no-cache libgcc=15.2.0-r5 libstdc++=15.2.0-r5
COPY --from=build /usr/local/bin/node /usr/local/bin/node
WORKDIR /app
ARG REA_BACKEND_ORIGIN=http://backend:8000
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    HOSTNAME=0.0.0.0 \
    PORT=3000 \
    REA_BACKEND_ORIGIN=${REA_BACKEND_ORIGIN}
COPY --from=build --chown=1000:1000 /app/.next/standalone ./
COPY --from=build --chown=1000:1000 /app/.next/static ./.next/static
USER 1000:1000
EXPOSE 3000
CMD ["node", "server.js"]

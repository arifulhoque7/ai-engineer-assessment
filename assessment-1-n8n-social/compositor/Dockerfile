FROM node:22-slim

# sharp ships prebuilt binaries for linux; no extra system deps needed on slim.
# NOTE: build context is the repo root (see docker-compose.yml) so that the
# static ../assets/logo.png is available to copy into the image.
WORKDIR /app

COPY compositor/package.json ./
RUN npm install --omit=dev

COPY compositor/server.js ./
# server.js resolves the logo at ../assets/logo.png, so place assets one level up.
COPY assets /assets

EXPOSE 49101
CMD ["node", "server.js"]

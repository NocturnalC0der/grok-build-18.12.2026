# Toolbox on the VPS (Debian 13, Docker, Pangolin Traefik already on 80/443)
First time: `cp deploy/.env.example deploy/.env`, replace placeholders on the server, never commit it. Image build needs network (pip + Playwright Chromium). No host port is published.
Check the provider (read-only): `docker inspect $(docker ps -qf name=traefik) --format '{{json .Args}} {{json .Mounts}}'`.
`--providers.docker` or a `docker.sock` mount: Docker provider. Labels in `deploy/compose.yml` are the route (Host `toolbox.rolandvan.com`, entrypoint `websecure`, TLS, port 8000).
`--providers.file` plus a dynamic-config mount: copy `deploy/traefik-dynamic.yml` into that directory and set `certResolver` to the same name as `TRAEFIK_CERTRESOLVER`. If both providers are on, use only one route.
Do not attach Pangolin auth or any other middleware. Agents must open `/mcp` and `/health` with no login wall. `TRAEFIK_NETWORK` (default `pangolin`) is the network Traefik is already on.
Build context is the repo root (`-f backend/Dockerfile`). Ignore file is `backend/.dockerignore`. `deploy.sh` copies it to `./.dockerignore` only when that root file is missing.
`web/dist` is optional and gitignored. The image builds without it. To serve the phone UI, build it into `web/dist` before up.
Deploy (on the server, in this checkout): `bash deploy/deploy.sh` — `git pull --ff-only`, `compose up -d --build`, prints `/health` from inside the container.
Teardown after the hackathon: `bash deploy/deploy.sh down` — removes the container and the `toolbox-data` volume.

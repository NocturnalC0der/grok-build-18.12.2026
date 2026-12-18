# Deploy (gateway VPS)

Everything runs from your Mac with one script; it needs SSH access to `gateway` (WireGuard on).

```bash
deploy/gateway.sh up            # copy code, build, start, add Traefik routes, check https health
deploy/gateway.sh status        # container status
deploy/gateway.sh logs          # follow the toolbox log
deploy/gateway.sh tab-token     # print the Chrome extension token (your terminal only)
deploy/gateway.sh demo-password # print the web-app password for demo@toolbox.local
deploy/gateway.sh down          # stop and remove both containers, the data volume and both Traefik routes
```

- **Services** (`deploy/compose.yml`): `toolbox` (FastAPI server + web app, https://toolbox.rolandvan.com) and
  `routa-site` (nginx serving `site/`, https://routa.rolandvan.com). Both live on their own `toolbox` network and
  publish their port only on `172.18.0.1` (18000, 18001), where the existing Pangolin Traefik reaches them.
- **Traefik:** `gateway.sh` adds fenced blocks (`# toolbox-begin/-end`, `# routa-begin/-end`) to
  `/opt/pangolin/config/traefik/dynamic_config.yml`, with a backup next to the file; `down` removes exactly those blocks.
- **Secrets:** `deploy/.env` is created on the server on the first `up` (tokens, vault master key, demo password).
  It is never copied back, printed only by the two commands above, and never committed. See `.env.example`.

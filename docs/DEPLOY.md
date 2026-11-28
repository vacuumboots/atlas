# Deploy runbook

**Status: live at https://atlas.returnspace.net as of 2026-11-27.** Deployed
without root, over SSH as `deploy`.

## What the host actually looks like

| Thing | State |
| :--- | :--- |
| DNS | Cloudflare (`emma`/`kip.ns.cloudflare.com`); `A atlas` was added by the owner, grey cloud, resolving |
| Droplet | `143.110.130.232`, 1 vCPU / 458 MB, zero swap, 2.9 GB free on `/` |
| SSH | only `deploy`, key-based; `deploy` is in the `sudo` group but sudo is password-protected, so there is no root over SSH |
| Console | has a login prompt, but `PermitRootLogin no`, `PasswordAuthentication no`, and neither root nor `deploy` has a password, so nothing can log in there |
| Web server | `caddy:2` in Docker, compose at `/srv/returnspace/docker-compose.yml`, Caddyfile at `/srv/returnspace/Caddyfile` |
| Ownership | `/srv` is root; `/srv/returnspace` and `/srv/caddy` are `deploy:deploy` |
| Tooling | `rsync 3.2.7`; the compose file is not tracked in the blog repo, so editing it on the host is safe |

## Why there is no root step

The original plan was a root-owned `/srv/atlas`. That is unnecessary: the whole
`/srv/returnspace` tree already belongs to `deploy`, and `jolly/` and
`jolly-films/` are other projects sitting in exactly the same arrangement. So the
build lives at `/srv/returnspace/atlas` and is mounted into the container at
`/srv/atlas`. No `mkdir` as root, no password reset, no console.

If root access is ever wanted for its own sake, the route is the DigitalOcean
panel: **Recovery** then **Reset Root Password**, which emails a new password for
the console login only. SSH root stays disabled, so the box's external posture
does not change. Nothing about this project needs it.

## What was done

1. DNS: `A atlas -> 143.110.130.232`, proxy off. Confirmed authoritatively:
   `dig @emma.ns.cloudflare.com +noall +answer atlas.returnspace.net A`.
2. Two mount lines added to the caddy service in
   `/srv/returnspace/docker-compose.yml`:

   ```yaml
         - /srv/returnspace/atlas:/srv/atlas:ro
         - /srv/returnspace/Caddyfile.atlas:/etc/caddy/Caddyfile.atlas:ro
   ```

3. `deploy/Caddyfile.atlas` copied to `/srv/returnspace/Caddyfile.atlas`, and one
   line appended to the main Caddyfile:

   ```
   import Caddyfile.atlas
   ```

   The import resolves relative to `/etc/caddy/`, which is why the block is mounted
   there rather than referenced by host path.
4. Merged config validated in the real image before any restart:

   ```bash
   docker run --rm \
     -v /srv/returnspace/Caddyfile:/etc/caddy/Caddyfile:ro \
     -v /srv/returnspace/Caddyfile.atlas:/etc/caddy/Caddyfile.atlas:ro \
     caddy:2 caddy validate --adapter caddyfile --config /etc/caddy/Caddyfile
   ```

5. `docker compose up -d caddy`. A restart is not enough; a new bind mount needs a
   recreate. Caddy issued the certificate by TLS-ALPN-01 within seconds and the
   blog kept serving.
6. `rsync -az --delete dist/ deploy@143.110.130.232:/srv/returnspace/atlas/`.

Backups from before the edit sit beside the originals as
`Caddyfile.bak.<epoch>` and `docker-compose.yml.bak.<epoch>`.

## Verification, as run

```
HTTP/2 200                                     # https://atlas.returnspace.net/
ok   index.html   ok   app.js                  # sha256 local == live, per file
ok   style.css    ok   graph.json
cache-control: public, max-age=60, must-revalidate    # graph.json
cache-control: public, max-age=86400                  # app.js
HTTP/2 404                                            # /.env
29 circles, 84 edges, 11 legend rows                  # in Chrome, over HTTPS
inspector opens, 21 relation pills, 2 sources, #node=… set
```

Reproduce:

```bash
R="--resolve atlas.returnspace.net:443:143.110.130.232"
curl -sI $R https://atlas.returnspace.net/ | head -1
for f in index.html app.js style.css index.json vendor/d3.v7.min.js; do
  a=$(shasum -a 256 "dist/$f" | cut -d' ' -f1)
  b=$(curl -s $R "https://atlas.returnspace.net/$f?cb=$RANDOM" | shasum -a 256 | cut -d' ' -f1)
  [ "$a" = "$b" ] && echo "ok   $f" || echo "DIFF $f"
done
n=emma-stone
a=$(shasum -a 256 "dist/notes/$n.json" | cut -d' ' -f1)
b=$(curl -s $R "https://atlas.returnspace.net/notes/$n.json?cb=$RANDOM" | shasum -a 256 | cut -d' ' -f1)
[ "$a" = "$b" ] && echo "ok   notes/$n.json" || echo "DIFF notes/$n.json"
```

The block above it is the run from 2026-11-27, before the index split: `graph.json`
no longer exists, and the same per-file check now covers `index.json` plus one
sampled note body.

Cache headers, as measured 2026-11-28: only the hashed assets (`app.js`, the CSS,
d3) send `cache-control: public, max-age=86400`. `index.html`, `index.json`,
`course.json` and `notes/*.json` send no `Cache-Control` at all, but Caddy sends a
strong `etag`, and every fetch in the app uses `cache: "no-cache"`, so the browser
revalidates and gets a 304 when nothing changed. That is why the split needed no
Caddy change: a stable body URL is safe when the fetch revalidates. If a rule is
ever added for `/notes/*`, give it `max-age=60, must-revalidate` to match.

The `--resolve` flag is not optional on this Mac: the local resolver cached the
NXDOMAIN from before the record existed, so plain `curl` fails with "could not
resolve host" while the site is perfectly up. `dig @1.1.1.1 atlas.returnspace.net`
is the honest check, and a browser on another network is unaffected. To clear it
locally: `sudo dscacheutil -flushcache; sudo killall -HUP mDNSResponder`.

## Automatic deploys

Wired 2026-11-27. Repo: **https://github.com/vacuumboots/atlas** (public).

- Deploy key: `~/.ssh/atlas_deploy`, project-specific and passphrase-free, public
  half appended to `deploy@143.110.130.232:~/.ssh/authorized_keys`. Not a personal
  key, so it can be revoked without touching anything else.
- Secrets: `ATLAS_SSH_HOST`, `ATLAS_SSH_USER`, `ATLAS_SSH_KEY`.
- A push to `main` builds, validates, asserts reproducibility, and rsyncs
  `dist/` to `/srv/returnspace/atlas/`. `workflow_dispatch` deploys too, which is
  how the first run was triggered.

Verified end to end: run `46081319297` deployed, and the live sha256 matched the
local build for all five files.

Rotation is two commands plus one secret update:

```bash
ssh-keygen -q -t ed25519 -C "atlas-deploy" -N '' -f ~/.ssh/atlas_deploy
ssh deploy@143.110.130.232 'sed -i "/atlas-deploy/d" ~/.ssh/authorized_keys'
ssh deploy@143.110.130.232 'cat >> ~/.ssh/authorized_keys' < ~/.ssh/atlas_deploy.pub
gh secret set ATLAS_SSH_KEY < ~/.ssh/atlas_deploy
```

## Reproducibility

`index.json`, `notes/*.json` and `course.json` are byte-identical on any machine: the
payload carries no timestamp, `meta.content_hash` identifies the dataset (and covers
the note bodies, so a prose edit changes it), and `SOURCE_DATE_EPOCH` adds an opt-in
build stamp without changing the bytes. CI rebuilds the files and `cmp`s them against
the first build, so a reintroduced timestamp fails the run rather than quietly
breaking every future hash check.

## Rollback

Delete the `import Caddyfile.atlas` line (or the file), then
`docker compose up -d caddy`. The atlas directory and the blog are independent;
`/srv/returnspace/public` is untouched, and the certificate is simply orphaned.

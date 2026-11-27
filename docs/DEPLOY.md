# Deploy runbook

Everything below was checked against the live host on 2026-11-27, not assumed.

## What the host actually looks like

| Thing | State |
| :--- | :--- |
| DNS | `returnspace.net` is on Cloudflare (`emma`/`kip.ns.cloudflare.com`); the apex is proxied; `atlas` has no record and there is no wildcard |
| Droplet | `143.110.130.232`, 1 vCPU / 458 MB, 2.9 GB free on `/`, zero swap |
| SSH | only `deploy`, key-based from the Mac; `deploy` is in the `sudo` group but sudo asks for a password, so no root over SSH |
| Web server | `caddy:2` in Docker, compose at `/srv/returnspace/docker-compose.yml`, Caddyfile at `/srv/returnspace/Caddyfile`, certs in `/srv/caddy` |
| Ownership | `/srv` is root; `/srv/returnspace` and `/srv/caddy` are `deploy:deploy` |
| Tooling | `rsync 3.2.7` present; the compose file is not tracked in the blog repo, so editing it on the host is safe |
| API access | no Cloudflare token on the Mac, so DNS cannot be set from here |

## Step 1: DNS (you, in the Cloudflare dashboard)

Anyone with the Cloudflare login has to do this. There is no token on this
machine, and the DNS is not editable from the droplet.

1. Open the `returnspace.net` zone, then **DNS**, then **Records**, then **Add record**.
2. Type `A`, name `atlas`, IPv4 address `143.110.130.232`.
3. Turn the proxy **off** (grey cloud, "DNS only").
4. Save.

Grey cloud is deliberate. Caddy issues its own certificate, and the cache headers
in `deploy/Caddyfile.atlas` are the ones `graph.json` needs. Proxying adds a second
cache layer between a deploy and the file, which is exactly the thing that makes a
stale graph hard to debug.

Confirm it resolves before doing anything else:

```bash
dig +short A atlas.returnspace.net      # expect 143.110.130.232
```

Caddy starts certificate work the moment its config names the host, so DNS has to
exist first or the logs fill with ACME retries.

## Step 2: Document root (you, once, in the DigitalOcean web console)

The console is the only root access. Two commands:

```bash
mkdir -p /srv/atlas
chown deploy:deploy /srv/atlas
```

That is the whole root step. Everything after this runs as `deploy`.

## Step 3: Serve it (as `deploy`, over SSH)

Add one volume to the caddy service so the container can see the build:

```yaml
# /srv/returnspace/docker-compose.yml, under services.caddy.volumes
      - /srv/atlas:/srv/atlas:ro
```

Then install the server block and recreate the container. A restart is not
enough; a new mount needs `up -d`.

```bash
scp deploy/Caddyfile.atlas deploy@143.110.130.232:/srv/returnspace/Caddyfile.atlas
ssh deploy@143.110.130.232
cd /srv/returnspace
grep -q 'import Caddyfile.atlas' Caddyfile || printf '\nimport Caddyfile.atlas\n' >> Caddyfile
docker compose up -d caddy
docker compose logs --tail=40 caddy | grep -i atlas
```

`import` at the top level of a Caddyfile pulls in sibling files, so the atlas block
stays its own file and the blog's generated password section is untouched.

## Step 4: Repo and secrets

The repo is local, on branch `main`. Once it is pushed:

```bash
gh repo create vacuumboots/atlas --public --source=. --remote=origin --push
```

Generate a deploy key that belongs to this project rather than reusing a personal
key, and authorise it for the `deploy` account:

```bash
ssh-keygen -t ed25519 -C "atlas-deploy" -N '' -f ~/.ssh/atlas_deploy
ssh deploy@143.110.130.232 'cat >> ~/.ssh/authorized_keys' < ~/.ssh/atlas_deploy.pub
gh secret set ATLAS_SSH_KEY  < ~/.ssh/atlas_deploy
gh secret set ATLAS_SSH_HOST -b 143.110.130.232
gh secret set ATLAS_SSH_USER -b deploy
```

Until all three secrets exist the deploy step prints a skip message and exits 0,
so an unconfigured repo stays green.

## Step 5: Prove it

Every one of these is a number or a byte count, not an impression.

```bash
# 1. TLS and status
curl -sI https://atlas.returnspace.net/ | head -1                 # HTTP/2 200

# 2. the live copy is this commit, file by file
for f in index.html app.js style.css graph.json; do
  a=$(shasum -a 256 "dist/$f" | cut -d' ' -f1)
  b=$(curl -s "https://atlas.returnspace.net/$f?cb=$RANDOM" | shasum -a 256 | cut -d' ' -f1)
  [ "$a" = "$b" ] && echo "ok   $f" || echo "DIFF $f"
done

# 3. cache policy by path
curl -sI https://atlas.returnspace.net/graph.json | grep -i cache-control   # max-age=60
curl -sI https://atlas.returnspace.net/app.js     | grep -i cache-control   # max-age=86400

# 4. the app runs against the live data
#    load it in a browser and check the badge reads the current node and edge count
```

## Rollback

The atlas is a directory of static files. To take the hostname out of service,
delete the `atlas.returnspace.net` block (or the `import` line) and
`docker compose up -d caddy`. Nothing else on the droplet depends on it, and
`/srv/returnspace/public` is untouched.

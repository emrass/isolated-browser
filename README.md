# isolated-browser

A remote-controlled browser for automation that should look like a normal user
and must not be able to touch the machine or network it runs on.

- **Browser:** [Camoufox](https://github.com/daijro/camoufox), a Firefox build that
  resists bot fingerprinting, served as a Playwright server. It runs headed on a
  virtual display, and a person can watch and take over through VNC/noVNC, for
  example to solve a captcha by hand.
- **Egress proxy:** squid that refuses private, loopback, link-local, CGNAT and
  reserved addresses, with an optional domain allowlist. Deployed so it is the
  browser's only way to the internet.

## Images

| Image | Tags | Contents |
| --- | --- | --- |
| `ghcr.io/emrass/isolated-browser` | `latest`, `sha-<commit>`, `playwright-<major>.<minor>` | Browser, VNC server (:5900), Playwright endpoint (:3000); also runs the noVNC relay (`websockify`) |
| `ghcr.io/emrass/isolated-browser-egress` | `latest`, `sha-<commit>` | The egress proxy (:3128) |

Built for `linux/amd64` on every change and weekly (base-image security fixes).

**Clients must use the same Playwright version as the server.** Playwright refuses
to connect across versions. Pin the browser image to the `playwright-<x.y>` tag
that matches your client (it keeps receiving security rebuilds) or to a
`sha-<commit>` tag. The current version is in
[browser/requirements.txt](browser/requirements.txt).

## Quick start

```bash
cd examples
printf 'BROWSER_WS_PATH=%s\nVNC_PASSWORD=%s\n' "$(openssl rand -hex 24)" "$(openssl rand -hex 4)" > .env
docker compose up -d
```

Connect from a client container on the `browser_internal` network:

```python
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.firefox.connect(f"ws://browser:3000/{ws_path}")
    page = browser.new_page()
    page.goto("https://example.com")
    print(page.title())
```

Watch or take over at `http://127.0.0.1:6080/vnc.html` (VNC password). A window
appears once a client opens a page.

## Browser configuration

| Variable | Default | Meaning |
| --- | --- | --- |
| `CAMOUFOX_WS_PATH` | required | Secret path of the websocket endpoint; it is the only access control on :3000 |
| `VNC_PASSWORD` | required | VNC password (first 8 characters count) |
| `EGRESS_PROXY` | required | Proxy for all browser traffic, e.g. `http://egress:3128` |
| `BROWSER_LOCALE` | `en-US` | Browser locale and `Accept-Language` |
| `TZ` | container default (UTC) | Time zone the browser reports |
| `FINGERPRINT_OS` | `windows` | OS the fingerprint imitates: `windows`, `macos`, `linux` |
| `SCREEN` | `1920x1080x24` | Virtual display size |
| `CAMOUFOX_PORT` | `3000` | Endpoint port |

**Persistent identity:** a fingerprint is generated once and stored in `/data`
(mount a volume), so cookies a site set, for example after a solved captcha,
stay valid across restarts. It is regenerated when the Camoufox release, OS or
locale changes; remove the volume to get a new identity. Browser contexts
themselves are not persisted: store cookies on the client side
(`context.storage_state()`) if you need them across runs.

**Name resolution:** the browser only resolves the proxy's hostname; Firefox
hands every other hostname to the proxy. Under gVisor, Docker's embedded DNS
does not work, so pin the proxy's address with `extra_hosts` (see the example).

## Egress configuration

| Variable / file | Default | Meaning |
| --- | --- | --- |
| `EGRESS_MODE` | `observe` | `observe`: any public site, every request logged. `enforce`: only domains in the allowlist |
| `/etc/squid/allowed_domains.txt` | empty | Mount your allowlist (one domain per line, `.example.com` includes subdomains) |

The private-address block applies in both modes and checks the resolved IP.
Logs go to the container output; HTTPS requests appear when their tunnel closes.
Mount a small tmpfs on `/var/log/squid`.

## Isolation: what the deployment must provide

The images do their part: non-root browser user, works with a read-only root
filesystem, the browser gets a throwaway home on `/tmp`, secrets are kept out of
the browser's environment. For the isolation to hold, also:

1. Put the browser on an **internal network** (no route out) shared only with the
   proxy, your client and the noVNC relay; give the proxy a second, normal network.
2. Run the browser under **gVisor** (`runtime: runsc`) so a browser exploit meets a
   user-space kernel, not the host's.
3. Use `read_only`, `cap_drop: [ALL]`, `no-new-privileges`, memory and process limits,
   and a writable `/tmp` tmpfs plus `shm_size` of about 1 GB.
4. Expose noVNC only behind access control.

[examples/docker-compose.yml](examples/docker-compose.yml) does 1 and 3; set
`BROWSER_RUNTIME=runsc` for 2.

## Versions

`camoufox` (Python package) pins its matching Camoufox browser release, and
`playwright` is pinned next to it in [browser/requirements.txt](browser/requirements.txt).
Bump them together and test: a mismatched browser and Playwright can hang at
launch.

## Use responsibly

This makes automated browsing harder to tell apart from a person. It does not
solve captchas. Respect the terms and rate limits of the sites you visit.

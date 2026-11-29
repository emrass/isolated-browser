"""Run Camoufox as a Playwright server with a fingerprint that survives restarts.

Anti-bot systems tie cookies to the browser fingerprint, so a captcha solved
once only helps if the next run looks like the same browser. The fingerprint
Camoufox generates is therefore stored in /data and reused; it is regenerated
only when the Camoufox version or the target OS changes (a stale user agent
would itself look suspicious).

Environment:
  CAMOUFOX_WS_PATH  required; secret path of the websocket endpoint
  EGRESS_PROXY      required; HTTP proxy all browser traffic must use
  CAMOUFOX_PORT     default 3000
  FINGERPRINT_OS    default "windows" (windows | macos | linux)
  BROWSER_LOCALE    default "en-US"
  STATE_DIR         default /data
"""

import base64
import json
import os
import signal
import subprocess
import sys
from pathlib import Path

from camoufox.pkgman import installed_verstr
from camoufox.utils import launch_options
from playwright._impl._driver import compute_driver_executable

# Variables that must never reach the browser process.
SECRET_ENV = {"CAMOUFOX_WS_PATH", "VNC_PASSWORD"}
FINGERPRINT_ENV_PREFIX = "CAMOU_CONFIG_"


def log(msg: str) -> None:
    print(f"[server] {msg}", flush=True)


def required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        sys.exit(f"[server] missing environment variable {name}")
    return value


def build_options() -> dict:
    return launch_options(
        headless=False,
        os=os.environ.get("FINGERPRINT_OS", "windows"),
        locale=os.environ.get("BROWSER_LOCALE", "en-US"),
        block_webrtc=True,
        geoip=False,
        humanize=True,
        proxy={"server": required("EGRESS_PROXY")},
    )


def apply_persisted_fingerprint(options: dict, state_file: Path) -> None:
    identity = {
        "camoufox": installed_verstr(),
        "os": os.environ.get("FINGERPRINT_OS", "windows"),
        "locale": os.environ.get("BROWSER_LOCALE", "en-US"),
    }
    env = options["env"]
    try:
        saved = json.loads(state_file.read_text())
        if saved.get("identity") == identity:
            for key in [k for k in env if k.startswith(FINGERPRINT_ENV_PREFIX)]:
                del env[key]
            env.update(saved["fingerprint_env"])
            log("reusing stored fingerprint")
            return
        log("stored fingerprint is for another Camoufox version or OS; generating a new one")
    except FileNotFoundError:
        log("no stored fingerprint; generating one")
    except (ValueError, KeyError) as exc:
        log(f"stored fingerprint unreadable ({exc}); generating a new one")

    fingerprint_env = {k: v for k, v in env.items() if k.startswith(FINGERPRINT_ENV_PREFIX)}
    tmp = state_file.with_suffix(".tmp")
    tmp.write_text(json.dumps({"identity": identity, "fingerprint_env": fingerprint_env}))
    tmp.replace(state_file)


def main() -> None:
    ws_path = required("CAMOUFOX_WS_PATH")
    port = int(os.environ.get("CAMOUFOX_PORT", "3000"))
    state_file = Path(os.environ.get("STATE_DIR", "/data")) / "fingerprint.json"

    # The root filesystem may be read-only. Camoufox needs $HOME/.camoufox to exist
    # before launch, and Firefox writes its home-directory files (downloads, font
    # and shader caches) there, so HOME points into the /tmp tmpfs. XDG_CACHE_HOME
    # stays /opt/cache for this process (camoufox finds its install there) and is
    # redirected for the browser only.
    browser_home = Path("/tmp/browser-home")
    for sub in (".camoufox", ".cache"):
        (browser_home / sub).mkdir(parents=True, exist_ok=True)
    os.environ["HOME"] = str(browser_home)

    options = build_options()
    for key in SECRET_ENV:
        options["env"].pop(key, None)
    apply_persisted_fingerprint(options, state_file)
    options["env"]["HOME"] = str(browser_home)
    options["env"]["XDG_CACHE_HOME"] = str(browser_home / ".cache")

    server_options = {
        "executablePath": options["executable_path"],
        "args": options["args"],
        "env": {k: str(v) for k, v in options["env"].items()},
        "firefoxUserPrefs": options["firefox_user_prefs"],
        "proxy": options["proxy"],
        "headless": False,
        "host": "0.0.0.0",
        "port": port,
        "wsPath": ws_path,
    }

    node, _cli = compute_driver_executable()
    driver_dir = Path(node).parent
    payload = base64.b64encode(json.dumps(server_options).encode()).decode()

    child = subprocess.Popen(
        [node, "/app/launch_server.js"],
        cwd=driver_dir,
        stdin=subprocess.PIPE,
        text=True,
    )
    assert child.stdin is not None
    child.stdin.write(payload)
    child.stdin.close()

    def forward(signum, _frame):
        child.send_signal(signum)

    signal.signal(signal.SIGTERM, forward)
    signal.signal(signal.SIGINT, forward)
    sys.exit(child.wait())


if __name__ == "__main__":
    main()

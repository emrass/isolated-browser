# Camoufox (a Firefox build that resists bot fingerprinting) exposed as a
# Playwright server. It runs headed on a virtual X display, so a person can
# watch and take over through VNC (e.g. to solve a captcha by hand).
#
# The same image also runs the noVNC web relay (command: websockify ...).
FROM python:3.12-slim-bookworm

ENV DEBIAN_FRONTEND=noninteractive \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONUNBUFFERED=1 \
    # Camoufox installs into (and later looks in) $XDG_CACHE_HOME/camoufox.
    # Outside $HOME, so the root filesystem can stay read-only at runtime.
    XDG_CACHE_HOME=/opt/cache

RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      tini ca-certificates \
      xvfb x11vnc novnc websockify \
      fonts-liberation fonts-dejavu-core fonts-noto-core fonts-noto-color-emoji \
 && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /app/requirements.txt
RUN pip install -r /app/requirements.txt \
 && python -m playwright install-deps firefox \
 && rm -rf /var/lib/apt/lists/*

# Installs the Camoufox browser release this camoufox package is pinned to
# (downloaded from the Camoufox GitHub releases) and the fingerprint model, which
# lands in site-packages. Run as root at build time; at runtime everything here is
# only read.
# Generating launch options once per fingerprint OS also writes the runtime font
# configuration into the install directory, which is read-only at runtime.
RUN python -m camoufox fetch \
 && python -c "from camoufox.pkgman import installed_verstr as v; print('camoufox browser', v())" \
 && python -c "from camoufox.utils import launch_options; [launch_options(os=o, headless=True, i_know_what_im_doing=True) for o in ('windows', 'macos', 'linux')]" \
 && chmod -R a+rX /opt/cache /usr/local/lib/python3.12/site-packages

# Unprivileged runtime user; /data holds the persisted fingerprint.
RUN useradd --create-home --uid 1000 browser \
 && mkdir -p /data && chown browser:browser /data

USER browser

COPY --chmod=0755 entrypoint.sh /app/
COPY --chmod=0644 server.py launch_server.js /app/

EXPOSE 3000 5900 6080
VOLUME ["/data"]
ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["/app/entrypoint.sh"]
